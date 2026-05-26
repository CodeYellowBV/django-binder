from binder.permissions.views import PermissionView
from binder.router import detail_route, list_route
from django.http import HttpResponse
from ..models import ContactPersonRating


class ContactPersonRatingView(PermissionView):
    model = ContactPersonRating

    @detail_route(name='double-rating', methods=['GET'], fetch_obj=True)
    def double_rating(self, request, obj: ContactPersonRating):
        return HttpResponse(str(obj.rating * 2))

    @list_route(name='total-rating', methods=['GET'])
    def total_rating(self, request):
        total = 0
        for rating in self.get_queryset(request):
            total += rating.rating
        return HttpResponse(str(total))
