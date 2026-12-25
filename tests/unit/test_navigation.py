import pytest

from basecoat_admin.domain.navigation import (
    Location,
    NavGroup,
    NavItem,
    Tab,
    TabGroup,
    mark_current,
    mark_current_tab,
    visible_groups,
)

INDEX = "/admin/"


def current(groups):
    return [item.link for group in groups for item in group.items if item.active]


def links(*addresses):
    return NavGroup(items=tuple(NavItem(title=address, link=address) for address in addresses))


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        ("/admin/", ["/admin/"]),
        ("/admin/shop/order/", ["/admin/shop/order/"]),
        ("/admin/shop/order/5/change/", ["/admin/shop/order/"]),
        ("/admin/shop/order/refunds/", ["/admin/shop/order/refunds/"]),
        ("/admin/shop/orderline/", []),
        ("/admin/auth/user/", []),
    ],
)
def test_the_most_specific_link_is_current(page, expected):
    group = links("/admin/", "/admin/shop/order/", "/admin/shop/order/refunds/")
    assert current(mark_current([group], Location.parse(page), index=INDEX)) == expected


def test_a_link_with_parameters_needs_the_same_parameters():
    group = links("/admin/shop/order/", "/admin/shop/order/?status=open")
    page = Location.parse("/admin/shop/order/?status=open&p=2")
    assert current(mark_current([group], page, index=INDEX)) == ["/admin/shop/order/?status=open"]
    page = Location.parse("/admin/shop/order/?status=closed")
    assert current(mark_current([group], page, index=INDEX)) == ["/admin/shop/order/"]


def test_an_explicit_answer_wins():
    group = NavGroup(
        items=(NavItem("a", "/admin/a/", active=False), NavItem("b", "/admin/b/", active=True)),
    )
    assert current(mark_current([group], Location.parse("/admin/a/"), index=INDEX)) == ["/admin/b/"]


def test_a_page_behind_a_tab_keeps_its_neighbour_current():
    group = links("/admin/shop/order/")
    tabs = [TabGroup(items=(Tab("Orders", "/admin/shop/order/"), Tab("Refunds", "/admin/shop/refund/")))]
    marked = mark_current([group], Location.parse("/admin/shop/refund/3/change/"), index=INDEX, tabs=tabs)
    assert current(marked) == ["/admin/shop/order/"]


def test_groups_with_the_current_item_are_open():
    child = NavItem("child", "/admin/x/y/")
    group = NavGroup(items=(NavItem("parent", "", items=(child,)),), collapsible=True)
    [closed] = mark_current([group], Location.parse("/admin/"), index=INDEX)
    [opened] = mark_current([group], Location.parse("/admin/x/y/"), index=INDEX)
    assert not closed.is_open
    assert opened.is_open
    assert opened.items[0].is_open
    assert links("/a/").is_open


def test_one_tab_is_current():
    tabs = (Tab("All", "/admin/shop/order/"), Tab("Open", "/admin/shop/order/?status=open"))
    marked = mark_current_tab(tabs, Location.parse("/admin/shop/order/?status=open"), index=INDEX)
    assert [tab.active for tab in marked] == [False, True]


def test_empty_groups_disappear():
    assert visible_groups([NavGroup(title="empty"), links("/a/")]) == (links("/a/"),)
