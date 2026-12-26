from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet, SnippetViewSetGroup

from support.models import HelpArticle, HelpTopic


class HelpArticleViewSet(SnippetViewSet):
    model = HelpArticle
    icon = "help"
    menu_label = "Questions and answers"
    list_display = ["title", "topic", "position", "is_published", "review_note"]
    list_filter = ["topic", "is_published"]
    search_fields = ["title", "body"]
    search_backend_name = None
    panels = [
        FieldPanel("title", heading="Question"),
        FieldPanel("body", heading="Answer"),
        FieldPanel("is_published", heading="Show in the shop"),
        FieldPanel("review_note"),
        MultiFieldPanel(
            [FieldPanel("topic"), FieldPanel("position"), FieldPanel("category")],
            heading="Where it appears",
        ),
        MultiFieldPanel(
            [FieldPanel("slug"), FieldPanel("summary"), FieldPanel("is_faq")],
            heading="More",
            classname="collapsed",
        ),
    ]


class HelpTopicViewSet(SnippetViewSet):
    model = HelpTopic
    icon = "list-ul"
    menu_label = "Topics"
    list_display = ["name", "icon", "position"]
    search_backend_name = None


class SupportViewSetGroup(SnippetViewSetGroup):
    items = (HelpArticleViewSet, HelpTopicViewSet)
    menu_label = "Support page"
    menu_icon = "help"
    menu_order = 160


register_snippet(SupportViewSetGroup)
