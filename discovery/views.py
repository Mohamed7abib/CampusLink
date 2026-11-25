from django.core.paginator import Paginator
from django.shortcuts import render

from .services import CONTENT_TYPES, normalize_filters, search_content, get_recommendations


def search(request):
    filters = normalize_filters(request.GET)
    results = search_content(filters, request.user)
    page_obj = Paginator(results, 12).get_page(request.GET.get("page"))
    query_params = request.GET.copy()
    query_params.pop("page", None)
    categories = sorted({
        result["category"] for result in results if result["category"]
    })
    return render(request, "discovery/search.html", {
        "page_obj": page_obj,
        "results": page_obj.object_list,
        "content_types": CONTENT_TYPES,
        "selected_types": filters.content_types,
        "selected_category": filters.category,
        "selected_sort": filters.sort,
        "query": filters.query,
        "date_from": request.GET.get("date_from", ""),
        "date_to": request.GET.get("date_to", ""),
        "categories": categories,
        "query_string": query_params.urlencode(),
        "recommendations": get_recommendations(request.user),
    })
