# Product requirements document

## Vision

*Print • Innovate • Explore.* One place in India to buy 3D-printing equipment and material, and to have an idea printed.

## Objectives

- A customer can buy a product in a few minutes, with or without an account.
- A customer with a 3D file gets a price and can follow the print until it arrives.
- Staff run the shop, the workshop and the books from one system.

Business objectives and how they are measured: [business objectives](../01-business/BUSINESS_OBJECTIVES.md).

## Target users

Retail customers, custom-print customers, gift buyers, company buyers and staff. See the [personas](../01-business/USER_PERSONAS.md).

## Scope

One seller, India, INR. What is in and out of scope is in the [BRD](../01-business/BRD.md#scope). Features and their state are in the [feature catalogue](FEATURE_CATALOG.md).

## Requirements

- 61 [functional requirements](FUNCTIONAL_REQUIREMENTS.md)
- [Non-functional requirements](NON_FUNCTIONAL_REQUIREMENTS.md): speed, security, accessibility, recovery
- [User stories](USER_STORIES.md) and [use cases](USE_CASES.md)
- [Acceptance criteria](ACCEPTANCE_CRITERIA.md)

## Main user journeys

```mermaid
journey
    title Buying a product
    section Find
      Search or browse: 5: Customer
      Check price with GST and stock: 5: Customer
    section Buy
      Enter address and see delivery: 4: Customer
      Pay with Razorpay: 4: Customer
    section Receive
      Emails and tracking: 5: Customer
      Return within 7 days if needed: 3: Customer
```

The scores show where the product is expected to feel easy or hard. They are the authors' estimate, not a measurement.

Other journeys: [user workflows](../05-processes/USER_WORKFLOWS.md).

## Dependencies

| Needs | For |
| --- | --- |
| Razorpay account in live mode | Payments and refunds |
| Delhivery account with a registered pickup location | Parcels |
| Mail provider | Confirming accounts and all order emails |
| Cloudinary account | Pictures and customer files |
| Render and Neon | Running the system |
| Accountant and lawyer | Tax and policy text |

## Known limitations

See [known issues](../13-project-management/KNOWN_ISSUES.md). The most important for users:

- Company requests for quote and purchase orders have no screens.
- Personalised products have no online price or payment.
- No SMS.

## Priorities and releases

Must, should and later are in the [product roadmap](PRODUCT_ROADMAP.md). Nothing is released to customers before the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md) allow it.
