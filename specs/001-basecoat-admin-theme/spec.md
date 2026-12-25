# Feature Specification: Basecoat theme for the Django admin

**Feature Branch**: `001-basecoat-admin-theme`

**Created**: 2026-12-25

**Status**: Draft

**Input**: User description: "A theme for the Django admin, based on Basecoat's CSS. Build it as a library, in a Dev
Container on WSL. Features follow django-unfold in principle, as the leading library. Design it with Clean
Architecture. Django 6.1 must be supported; add backward compatibility beyond it and verify it. Run the tests in
parallel with pytest-xdist. Use Spec Kit."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A themed admin without code changes (Priority: P1)

A developer installs the package, adds one line to the settings, and every admin page has the new look, including the
pages of apps that know nothing about the theme.

**Why this priority**: it is the product; everything else builds on it.

**Independent Test**: open every built-in admin page of a project that only uses plain `admin.ModelAdmin`.

**Acceptance Scenarios**:

1. **Given** a project with plain admin classes, **When** the app is added before the Django admin, **Then** the login,
   index, app index, list, add, change, delete, history and password pages render in the theme and keep working.
2. **Given** a visitor whose system prefers dark mode, **When** a page loads, **Then** it is dark from the first paint;
   the theme switch overrides this and the choice is remembered.
3. **Given** a narrow screen, **When** a page loads, **Then** the navigation is reachable from a button and lists and
   forms can be used without the page itself scrolling sideways.

### User Story 2 - The same package on several Django versions (Priority: P1)

A team on an older supported Django release and a team on Django 6.1 use the same package version.

**Why this priority**: stated as a hard requirement.

**Independent Test**: run the full suite once per version combination.

**Acceptance Scenarios**:

1. **Given** Django 5.2, 6.0 or 6.1, **When** the suite runs, **Then** it passes without version-specific settings.
2. **Given** Django 6.1 and an action offered on the change form, **When** the form is opened and the action is run,
   **Then** the action is offered and works.
3. **Given** a strict nonce-based Content Security Policy, **When** pages load, **Then** nothing is blocked.

### User Story 3 - Branding and navigation from settings (Priority: P2)

A developer sets title, logo, colours, environment label, sidebar groups with icons, badges and permissions, tabs above
lists, account links, languages and the login image from one settings dictionary with django-unfold's keys.

**Why this priority**: the first thing teams adapt, and the main migration path from django-unfold.

**Independent Test**: change each key and look for its effect on the page.

**Acceptance Scenarios**:

1. **Given** navigation groups with a permission callback, **When** a user without it opens the admin, **Then** the item
   is absent and the others are shown.
2. **Given** a list page that belongs to a navigation item, **When** it is open, **Then** exactly that item is current.
3. **Given** a named accent or a colour scale, **When** a page loads, **Then** buttons and focus rings use it in light
   and dark mode.

### User Story 4 - Actions where they are needed (Priority: P2)

A developer adds buttons above a list, on each row, on the change form and next to Save, optionally grouped in menus,
with icons, variants and permissions, and with a dialog that asks for input or confirmation first.

**Why this priority**: the most used extension of django-unfold.

**Independent Test**: declare one action per place and run each.

**Acceptance Scenarios**:

1. **Given** an action with permissions, **When** a user lacks them, **Then** it is not shown and its address is refused.
2. **Given** an action next to Save, **When** it is pressed, **Then** the object is saved and then the action runs.
3. **Given** an action with a dialog, **When** its form is invalid, **Then** the errors are shown and nothing runs.

### User Story 5 - Finding records (Priority: P2)

An editor narrows a list with dropdown, text, number, date, checkbox, radio and autocomplete filters, sees coloured
labels and two-line headers in columns, and opens related rows in place.

**Independent Test**: apply each filter alone and combined with search and ordering.

**Why this priority**: lists are where editors spend their time.

**Acceptance Scenarios**:

1. **Given** a number range filter, **When** a lower bound is applied, **Then** only matching rows are listed and search
   and ordering are kept.
2. **Given** an invalid value in the address, **When** the list opens, **Then** the filter is ignored and no error page
   is shown.

### User Story 6 - Comfortable forms (Priority: P2)

An editor works with fieldsets and inlines as tabs, paginated, sortable and unrelated inlines, fields that depend on
other fields, switches, and a warning before unsaved changes are lost.

**Why this priority**: large forms are the weak point of the default admin.

**Independent Test**: edit an object with all of these and save.

**Acceptance Scenarios**:

1. **Given** an error in a hidden tab, **When** the form is shown again, **Then** that tab is open and marked.
2. **Given** a paginated inline, **When** page 2 is saved, **Then** rows on other pages are untouched.
3. **Given** a conditional field, **When** its condition is not met, **Then** it is hidden; when met, it appears.

### User Story 7 - Command search (Priority: P3)

A user presses Ctrl+K (or Cmd+K), types, and jumps to a model or a record.

**Why this priority**: valuable, but every target is also reachable by navigation.

**Independent Test**: search as users with different permissions.

**Acceptance Scenarios**:

1. **Given** a user without view permission on a model, **When** they search, **Then** neither it nor its records appear.

### User Story 8 - A dashboard from components (Priority: P3)

A developer replaces the index with cards, tables, progress bars, trackers and charts, without writing CSS.

**Why this priority**: optional; the default index is useful by itself.

**Independent Test**: render an index template that uses each component.

**Acceptance Scenarios**:

1. **Given** a dashboard callback, **When** the index opens, **Then** the template receives its context.

### Edge Cases

- A project defines its own `AdminSite` that is not ours: pages still render, without the settings-driven parts.
- Navigation links whose path is a prefix of another (`/book/` and `/bookshelf/`): only the right one is current.
- Popups (related object windows) show no navigation and still return the chosen value.
- A label or header value contains HTML: it is shown as text.
- A callable in the settings raises: the error is not swallowed.
- Right-to-left languages: layout mirrors.
- A list without results, and a user without any permission: a clear empty state.
- A colour setting contains something that is not a colour: refused with a configuration error.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Every built-in admin and admin authentication page MUST be themed, for classes that use the theme and for
  those that do not.
- **FR-002**: Light, dark and system modes MUST be available; the choice is remembered and applied before first paint.
- **FR-003**: The package MUST work on Django 5.2, 6.0 and 6.1, on every Python version from 3.12 that each supports.
- **FR-004**: Django 6.1's change form actions MUST be available.
- **FR-005**: No page of the theme may need inline script or style permission in a Content Security Policy.
- **FR-006**: One settings dictionary MUST configure branding, colours, navigation, tabs, account, languages, login,
  search, extra styles and scripts, dashboard and global context, using django-unfold's key names.
- **FR-007**: Values MAY be constants, callables or dotted paths, as in django-unfold.
- **FR-008**: Actions MUST be available in list, row, detail and submit-line positions, with menus, icons, variants,
  permissions and dialogs; permission is checked when shown and when run.
- **FR-009**: Column display MUST support labels, headers, images, menus and booleans, with all content escaped.
- **FR-010**: Filters MUST cover dropdown, multiple dropdown, text, number, number range, slider, date range, date-time
  range, radio, checkbox and autocomplete, keep other parameters, and tolerate invalid input.
- **FR-011**: Forms MUST support tabs for fieldsets and inlines, conditional fields, an unsaved-changes warning, and
  read-only value preprocessing.
- **FR-012**: Inlines MUST support tabs, collapsing, pagination, ordering, counts, and models without a foreign key.
- **FR-013**: Lists MUST support full width, a filter sheet or panel, ordering by drag and drop, expandable sections and
  a paginator that does not count.
- **FR-014**: Command search MUST cover models, and optionally records and a custom callback, within view permissions.
- **FR-015**: Reusable dashboard components MUST be available to templates.
- **FR-016**: The interface text MUST be translatable, with English and Japanese included.
- **FR-017**: The package MUST be installable without Node.js.
- **FR-018**: A feature list MUST state which django-unfold features are supported, different or missing.

### Key Entities

- **Theme**: named accent or colour scale, radius, style pack, forced mode; resolves to light and dark tokens.
- **Navigation group / item**: title, icon, link, badge, permission, current state, nested items.
- **Tab group**: the pages it appears on, and its items.
- **Action**: position, title, icon, variant, permissions, address, optional dialog.
- **Filter**: owned parameters, current values, form.
- **Search result**: title, description, link, kind.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A developer gets a themed admin with one line of settings, in under 5 minutes.
- **SC-002**: 100% of the test suite passes on every supported combination of Django and Python.
- **SC-003**: With a strict policy, browser tests of the main pages record zero policy violations.
- **SC-004**: Rendering a list issues no more database queries than the default admin does for the same list.
- **SC-005**: A settings dictionary for branding, navigation and tabs moves over from django-unfold by renaming it, apart
  from icon names without an equivalent, which are listed.
- **SC-006**: Text and controls meet a contrast ratio of 4.5:1 with the default theme in both modes.

## Assumptions

- "Backward compatibility" means every Django release that still receives security fixes: 5.2 LTS, 6.0 and 6.1. Django
  4.2 and 5.1 have reached end of life, and django-unfold itself requires 5.2.
- "pytest-dist" refers to `pytest-xdist`.
- The working name is `django-basecoat-admin` (free on PyPI on 2026-12-25). Publishing is out of scope.
- Integrations with third-party packages (import-export, simple-history, guardian, constance, ...), nested inlines,
  datasets and the crispy-forms template pack are out of scope for this feature and recorded as missing.
- Supported browsers are the current versions of Chrome, Edge, Firefox and Safari, as Basecoat requires.
