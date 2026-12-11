# Storefront performance

The original stack renders catalog routes and product detail in Next.js. This work adds server rendering for Wagtail content, bounded Wagtail renditions, compressed WebP starter artwork, font subsetting, debounced suggestions with cancellation, and lazy loading for card images and quick-view interactivity.

The public Wagtail response has a 30-second Next.js revalidation interval. Private cart badges use `no-store`. Product and stock queries remain paginated and batch variant and inventory reads.

Targets are Lighthouse Performance 90, Accessibility 95, SEO 95, Best Practices 95, LCP 2.5 seconds, CLS 0.1 and INP 200 milliseconds. Staging should be measured with live catalog assets, a warmed deployment and published editorial content. See [testing](testing_report.md) for the local environment.
