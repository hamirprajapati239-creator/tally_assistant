import os
import json
import pandas as pd
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .models import DataFile, QueryLog
from .forms import UploadForm
from . import ai_engine


def load_dataframe(data_file):
    path = data_file.file.path
    ext = os.path.splitext(path)[1].lower()
    if ext == '.csv':
        return pd.read_csv(path)
    else:
        return pd.read_excel(path)


def index(request):
    files = DataFile.objects.order_by('-uploaded_at')
    return render(request, 'core/index.html', {'files': files})


def upload(request):
    if request.method == 'POST':
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            data_file = form.save(commit=False)
            data_file.save()
            try:
                df = load_dataframe(data_file)
                data_file.row_count = len(df)
                data_file.columns = ', '.join(df.columns.tolist())
                data_file.save()
                messages.success(request, f"Uploaded '{data_file.name}' — {len(df)} rows loaded.")
                return redirect('data_view', pk=data_file.pk)
            except Exception as e:
                data_file.delete()
                messages.error(request, f"Could not parse file: {e}")
    else:
        form = UploadForm()
    return render(request, 'core/upload.html', {'form': form})


def data_view(request, pk):
    data_file = get_object_or_404(DataFile, pk=pk)
    search = request.GET.get('q', '').strip()
    page = int(request.GET.get('page', 1))
    per_page = 50

    try:
        df = load_dataframe(data_file)
        if search:
            mask = df.apply(
                lambda col: col.astype(str).str.contains(search, case=False, na=False)
            ).any(axis=1)
            df = df[mask]

        total_rows = len(df)
        start = (page - 1) * per_page
        end = start + per_page
        page_df = df.iloc[start:end]

        columns = df.columns.tolist()
        rows = page_df.fillna('').values.tolist()
        total_pages = max(1, (total_rows + per_page - 1) // per_page)
    except Exception as e:
        messages.error(request, f"Error reading file: {e}")
        columns, rows, total_rows, total_pages = [], [], 0, 1

    return render(request, 'core/data_view.html', {
        'data_file': data_file,
        'columns': columns,
        'rows': rows,
        'search': search,
        'page': page,
        'total_pages': total_pages,
        'total_rows': total_rows,
        'page_range': range(max(1, page - 2), min(total_pages + 1, page + 3)),
    })


def ask(request, pk):
    data_file = get_object_or_404(DataFile, pk=pk)
    recent_queries = data_file.queries.all()[:10]
    result = None

    if request.method == 'POST':
        question = request.POST.get('question', '').strip()
        if question:
            try:
                df = load_dataframe(data_file)
                result = ai_engine.answer(df, question)
                QueryLog.objects.create(
                    data_file=data_file,
                    question=question,
                    answer=result['answer'],
                )
            except Exception as e:
                result = {
                    'question': question,
                    'answer': f"Something went wrong: {e}",
                    'table': None,
                    'chart': None,
                    'error': True,
                }

    # Suggested questions based on available columns
    suggestions = build_suggestions(data_file)

    return render(request, 'core/ask.html', {
        'data_file': data_file,
        'result': result,
        'recent_queries': recent_queries,
        'suggestions': suggestions,
        'chart_json': json.dumps(result['chart']) if result and result.get('chart') else None,
    })


def delete_file(request, pk):
    data_file = get_object_or_404(DataFile, pk=pk)
    if request.method == 'POST':
        name = data_file.name
        try:
            os.remove(data_file.file.path)
        except OSError:
            pass
        data_file.delete()
        messages.success(request, f"'{name}' deleted.")
    return redirect('index')


def build_suggestions(data_file):
    cols = data_file.columns.lower()
    suggestions = ['Show data summary', 'Total sales', 'Monthly trends']
    if 'customer' in cols or 'party' in cols or 'client' in cols:
        suggestions.append('Top customers')
    if 'status' in cols or 'paid' in cols or 'outstanding' in cols:
        suggestions.append('Outstanding invoices')
    if 'product' in cols or 'item' in cols:
        suggestions.append('Top selling products')
    if 'gst' in cols or 'tax' in cols:
        suggestions.append('GST payable this quarter')
    suggestions.append('Sales for last month')
    return suggestions
