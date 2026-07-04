from rest_framework.routers import DefaultRouter

from accounting.views import BillViewSet, ExpenseViewSet

app_name = "accounting"

router = DefaultRouter()
router.register("expenses", ExpenseViewSet, basename="expense")
router.register("bills", BillViewSet, basename="bill")

urlpatterns = router.urls
