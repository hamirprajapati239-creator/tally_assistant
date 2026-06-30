"""
Rule-based query engine that maps natural language questions to pandas operations.
No external API needed — works offline with any CSV/Excel export from Tally.
"""

import pandas as pd
from datetime import datetime, timedelta


def find_col(df, candidates):
    """Return the first column name that matches any candidate (partial, case-insensitive)."""
    cols_lower = {c.lower(): c for c in df.columns}
    for c in candidates:
        if c.lower() in cols_lower:
            return cols_lower[c.lower()]
    # Try partial match
    for c in candidates:
        for col_l, col in cols_lower.items():
            if c.lower() in col_l:
                return col
    return None


def clean_numeric(series):
    """Strip currency symbols and commas, then convert to float."""
    return pd.to_numeric(
        series.astype(str).str.replace(r'[₹,\s]', '', regex=True),
        errors='coerce'
    )


def detect_columns(df):
    amount_col   = find_col(df, ['amount', 'total', 'sales', 'invoice_amount', 'net_amount', 'grand_total', 'value'])
    customer_col = find_col(df, ['customer', 'customer_name', 'party', 'client', 'buyer', 'ledger'])
    date_col     = find_col(df, ['date', 'invoice_date', 'voucher_date', 'transaction_date', 'created_at'])
    status_col   = find_col(df, ['status', 'paid', 'payment_status', 'outstanding', 'balance_due'])
    product_col  = find_col(df, ['product', 'item', 'item_name', 'stock_item', 'description', 'goods'])
    gst_col      = find_col(df, ['gst', 'tax', 'cgst', 'sgst', 'igst', 'gst_amount', 'tax_amount'])
    return amount_col, customer_col, date_col, status_col, product_col, gst_col


def prepare_df(df):
    """Parse dates and amounts in-place, return a clean copy."""
    df = df.copy()
    _, _, date_col, _, _, _ = detect_columns(df)
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce', dayfirst=True)
    return df


def answer(df, question):
    q = question.lower().strip()
    df = prepare_df(df)
    amount_col, customer_col, date_col, status_col, product_col, gst_col = detect_columns(df)

    if amount_col:
        df[amount_col] = clean_numeric(df[amount_col])

    result = {
        'question': question,
        'answer': '',
        'table': None,        # list of dicts for tabular display
        'chart': None,        # {'labels': [...], 'values': [...], 'type': 'bar'|'line'}
        'error': False,
    }

    # --- total sales / revenue ---
    if any(kw in q for kw in ['total sales', 'total revenue', 'revenue', 'total amount']):
        if not amount_col:
            result['answer'] = "No sales/amount column found in your data."
            return result
        total = df[amount_col].sum()
        count = len(df)
        result['answer'] = f"Total sales: ₹{total:,.2f} across {count} transactions"

    # --- top customers ---
    elif any(kw in q for kw in ['top customer', 'best customer', 'customer sales', 'which customer']):
        if not (customer_col and amount_col):
            result['answer'] = "Need both a customer and an amount column."
            return result
        grp = df.groupby(customer_col)[amount_col].sum().sort_values(ascending=False).head(10)
        result['answer'] = f"Top {len(grp)} customers by total sales:"
        result['table'] = grp.reset_index().rename(
            columns={customer_col: 'Customer', amount_col: 'Total (₹)'}
        ).to_dict('records')
        result['chart'] = {'labels': grp.index.tolist(), 'values': grp.round(2).tolist(), 'type': 'bar'}

    # --- outstanding / unpaid invoices ---
    elif any(kw in q for kw in ['outstanding', 'unpaid', 'pending payment', 'not paid', 'due invoice']):
        if status_col:
            unpaid_mask = df[status_col].astype(str).str.lower().isin(
                ['unpaid', 'pending', 'outstanding', 'due', 'no', 'false', '0', 'open']
            )
            unpaid = df[unpaid_mask]
        else:
            # No status column — just show all with a note
            unpaid = df
            result['answer'] = "No payment status column found. Showing all records:\n"

        count = len(unpaid)
        total = unpaid[amount_col].sum() if amount_col else 0
        result['answer'] += f"{count} outstanding invoice(s)"
        if amount_col:
            result['answer'] += f" totalling ₹{total:,.2f}"
        cols_to_show = [c for c in [date_col, customer_col, amount_col, status_col] if c]
        result['table'] = unpaid[cols_to_show].head(20).to_dict('records') if cols_to_show else unpaid.head(20).to_dict('records')

    # --- monthly trends ---
    elif any(kw in q for kw in ['monthly', 'by month', 'month wise', 'trend', 'over time']):
        if not (date_col and amount_col):
            result['answer'] = "Need a date column and amount column for trend analysis."
            return result
        monthly = (
            df.dropna(subset=[date_col])
            .groupby(df[date_col].dt.to_period('M'))[amount_col]
            .sum()
        )
        monthly.index = monthly.index.astype(str)
        result['answer'] = f"Monthly sales across {len(monthly)} months:"
        result['table'] = [{'Month': k, 'Sales (₹)': round(v, 2)} for k, v in monthly.items()]
        result['chart'] = {'labels': monthly.index.tolist(), 'values': monthly.round(2).tolist(), 'type': 'line'}

    # --- GST ---
    elif any(kw in q for kw in ['gst', 'tax payable', 'tax amount', 'gst payable']):
        if gst_col:
            gst_series = clean_numeric(df[gst_col])
            total_gst = gst_series.sum()
            result['answer'] = f"Total GST collected: ₹{total_gst:,.2f}"
            result['table'] = df[[gst_col]].head(20).rename(columns={gst_col: 'GST Amount'}).to_dict('records')
        elif amount_col:
            total = df[amount_col].sum()
            result['answer'] = (
                f"No GST column found in your data.\n"
                f"Estimated GST @ 18% on total sales ₹{total:,.2f} = ₹{total * 0.18:,.2f}"
            )
        else:
            result['answer'] = "No GST or amount column found."

    # --- top products ---
    elif any(kw in q for kw in ['top product', 'best selling', 'product', 'item sales', 'selling item']):
        if not (product_col and amount_col):
            result['answer'] = "Need a product/item column and amount column."
            return result
        grp = df.groupby(product_col)[amount_col].sum().sort_values(ascending=False).head(10)
        result['answer'] = f"Top {len(grp)} products by sales:"
        result['table'] = grp.reset_index().rename(
            columns={product_col: 'Product', amount_col: 'Total (₹)'}
        ).to_dict('records')
        result['chart'] = {'labels': grp.index.tolist(), 'values': grp.round(2).tolist(), 'type': 'bar'}

    # --- last month / this month ---
    elif any(kw in q for kw in ['last month', 'this month', 'current month']):
        if not (date_col and amount_col):
            result['answer'] = "Need date and amount columns for period queries."
            return result
        now = datetime.now()
        if 'last month' in q:
            first_of_this = now.replace(day=1)
            target = first_of_this - timedelta(days=1)
        else:
            target = now
        mask = (df[date_col].dt.month == target.month) & (df[date_col].dt.year == target.year)
        filtered = df[mask]
        total = filtered[amount_col].sum()
        label = target.strftime('%B %Y')
        result['answer'] = f"Sales for {label}: ₹{total:,.2f} ({len(filtered)} transactions)"
        result['table'] = filtered.head(20).to_dict('records')

    # --- profit / comparison ---
    elif any(kw in q for kw in ['profit', 'loss', 'decrease', 'increase', 'compare']):
        if date_col and amount_col:
            now = datetime.now()
            this_m = df[(df[date_col].dt.month == now.month) & (df[date_col].dt.year == now.year)][amount_col].sum()
            last_month_dt = (now.replace(day=1) - timedelta(days=1))
            last_m = df[(df[date_col].dt.month == last_month_dt.month) & (df[date_col].dt.year == last_month_dt.year)][amount_col].sum()
            diff = this_m - last_m
            pct = (diff / last_m * 100) if last_m else 0
            direction = "up" if diff >= 0 else "down"
            result['answer'] = (
                f"This month: ₹{this_m:,.2f} | Last month: ₹{last_m:,.2f}\n"
                f"Sales are {direction} ₹{abs(diff):,.2f} ({abs(pct):.1f}%)"
            )
        else:
            result['answer'] = "Need date and amount columns for comparison."

    # --- summary / overview ---
    elif any(kw in q for kw in ['summary', 'overview', 'show data', 'data summary']):
        info = {'Total Records': len(df), 'Columns': len(df.columns)}
        if amount_col:
            info['Total Amount (₹)'] = f"{df[amount_col].sum():,.2f}"
            info['Average Amount (₹)'] = f"{df[amount_col].mean():,.2f}"
        if customer_col:
            info['Unique Customers'] = df[customer_col].nunique()
        if product_col:
            info['Unique Products'] = df[product_col].nunique()
        if date_col:
            valid_dates = df[date_col].dropna()
            if not valid_dates.empty:
                info['Date Range'] = f"{valid_dates.min().strftime('%d %b %Y')} – {valid_dates.max().strftime('%d %b %Y')}"
        result['answer'] = "Data overview:"
        result['table'] = [{'Metric': k, 'Value': v} for k, v in info.items()]

    else:
        result['answer'] = (
            "I can answer questions like:\n"
            "• Total sales / revenue\n"
            "• Top customers\n"
            "• Outstanding / unpaid invoices\n"
            "• Monthly sales trends\n"
            "• GST payable\n"
            "• Top selling products\n"
            "• Sales for last month / this month\n"
            "• Data summary"
        )

    return result
