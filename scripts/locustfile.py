from locust import HttpUser, between, task


class StorefrontUser(HttpUser):
    wait_time = between(0.5, 2.0)

    @task(4)
    def browse_categories_and_products(self) -> None:
        self.client.get("/api/v1/catalog/categories/")
        self.client.get("/api/v1/catalog/products/")

    @task(3)
    def search_products(self) -> None:
        self.client.get("/api/v1/catalog/products/?q=printer")

    @task(2)
    def view_cart(self) -> None:
        self.client.get("/api/v1/cart/")

    @task(1)
    def check_checkout_serviceability(self) -> None:
        self.client.get("/api/v1/checkout/serviceability/?pin_code=560001")
