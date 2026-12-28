# Reviews and questions

`reviews` · Implemented

## Business purpose

Ratings of buyers and questions on product pages, shown after staff publish them.

## Design

Every review and question waits until staff have read it. Staff publish, reject and answer; the customer's words and stars are read-only, and staff cannot add a review, so each one comes from a real buyer.

## Features

- One to five stars with a title and text, one review per customer and product
- Average and spread of the published stars
- A reply of the shop under a review
- Questions with an answer
- Waiting reviews and questions on the admin home page

## Rules

- Only a customer whose order of the product was delivered can review it. Writing again replaces the review, and staff read it again.
- The shop shows the first name only. Search engines get the average only when a review is published.
- A question needs an answer before it can be published.
- Closing an account deletes its reviews and questions. The download of personal data includes them.

## Screens

Shop: product page. Django admin: product reviews and product questions.

## Permissions

Signed-in customers write. Product managers, support agents and admins publish and answer.

## Processes

None documented.

## Integrations

None.

## Testing

Who may write, publishing, replies, the average, and closing an account.

## Known limitations

- The shop list and the cards do not show stars yet.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-172 | [`reviews.ProductReview`](../../06-database/tables/reviews.md#db-172--reviewsproductreview) | A buyer's rating and words about a product, one per customer and product, shown after staff publish it |
| DB-173 | [`reviews.ProductQuestion`](../../06-database/tables/reviews.md#db-173--reviewsproductquestion) | A customer's question on a product page and the shop's answer |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `can_review` | `reviews/services.py` | — |
| `submit_review` | `reviews/services.py` | Save the customer's review. Writing again replaces it, and staff read it again. |
| `ask_question` | `reviews/services.py` | — |
| `moderate` | `reviews/services.py` | Publish or reject, with the shop's reply (review) or answer (question). |
| `rating_summary` | `reviews/services.py` | Average, number and spread of the published reviews. ``average`` is None without any. |
| `export_for_user` | `reviews/services.py` | What the customer wrote, for the download of their own data. |
| `delete_for_user` | `reviews/services.py` | Closing an account removes the reviews and questions: they carry the customer's words. |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-396](../../07-api/api-modules/catalog.md#api-396--get-apiv1catalogproductsslugslugquestions) | GET `/api/v1/catalog/products/<slug:slug>/questions/` | IsAuthenticatedOrReadOnly |
| [API-397](../../07-api/api-modules/catalog.md#api-397--post-apiv1catalogproductsslugslugquestions) | POST `/api/v1/catalog/products/<slug:slug>/questions/` | IsAuthenticatedOrReadOnly |
| [API-398](../../07-api/api-modules/catalog.md#api-398--get-apiv1catalogproductsslugslugreviews) | GET `/api/v1/catalog/products/<slug:slug>/reviews/` | IsAuthenticatedOrReadOnly |
| [API-399](../../07-api/api-modules/catalog.md#api-399--post-apiv1catalogproductsslugslugreviews) | POST `/api/v1/catalog/products/<slug:slug>/reviews/` | IsAuthenticatedOrReadOnly |
| [API-400](../../07-api/api-modules/catalog.md#api-400--get-apiv1catalogproductsslugslugreviewsmine) | GET `/api/v1/catalog/products/<slug:slug>/reviews/mine/` | Signed in |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| product reviews | Publish selected; Reject selected |
| product questions | Publish selected; Reject selected |

### Dependencies and tests

- **Uses:** [audit](audit.md), [catalog](catalog.md), [common](common.md), [orders](orders.md)
- **Used by:** [accounts](accounts.md), [notifications](notifications.md)
- **Tests** in `backend/reviews/tests/`: `test_reviews.py`

<!-- generated:end -->
