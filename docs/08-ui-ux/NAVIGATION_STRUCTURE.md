# Navigation structure

Where the links of the shop come from and where they lead.

```mermaid
flowchart LR
    subgraph Header
        A1[Shop] --> A2[Categories]
        A3[Custom 3D Printing]
        A4[Personalised Products]
        A5[Corporate Orders]
        A6[Compare]
        A7[My Quotes]
        A8[Support]
        A9[Search, wishlist, cart, account]
    end
    subgraph Account menu
        B1[Orders]
        B2[Quotations]
        B3[Wishlist]
        B4[Invoices]
        B5[Returns]
        B6[Uploaded models]
        B7[Personalised designs]
        B8[Support]
    end
    subgraph Footer
        C1[Shop]
        C2[Customer]
        C3[Shipping, returns, privacy, terms]
    end
    A9 --> B1
```

- **Header and footer** come from the published Wagtail home page. Without one, the shop uses the built-in links above.
- **Account menu:** a side menu on wide screens. The one list of its pages is `accountPages` in the shop code.
- **Phones:** the links are behind the menu button. Escape or a tap outside closes it.
- **Filters** are part of the address, so a filtered page can be shared.
- **Pages that need an account** show a sign-in prompt and return to the page afterwards.
- **Redirects** of old addresses are kept in Django admin under *Redirects*.

Django admin has its own side menu with the sections listed in the [administration guide](../12-operations/ADMINISTRATION_GUIDE.md).
