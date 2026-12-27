.. SPDX-FileCopyrightText: 2026 LibreCode coop and contributors
.. SPDX-License-Identifier: CC-BY-3.0

Configuration
===============

LibreSign documents in Unified Search
-------------------------------------

LibreSign documents appear in Nextcloud Unified Search, the search box in the
top bar, by default. The **LibreSign search results** policy controls this for
the whole instance, for a group or for a single account.

To hide LibreSign documents from the search for everyone:

#. Open **Administration settings** > **LibreSign**.
#. Under **Document signing settings**, find **LibreSign search results** in
   the **System behavior** category and select **Configure**.
#. Next to **Default**, select **Change**.
#. Turn off **Show LibreSign documents in search results**.
#. Decide whether to keep **Allow lower-level customization** on. When it is
   on, rules for groups and accounts can set a different value. When it is
   off, everyone follows this value.
#. Save the changes.

To set a different value for a group or an account, select **Create rule** in
the same dialog. A rule for an account takes priority over a rule for a group,
and a rule for a group takes priority over the default. Users cannot change
this setting for themselves.

When the policy is disabled for an account:

- LibreSign is not listed in Unified Search, and a direct request to the
  search API returns no LibreSign documents;
- document permissions, signature requests and the file list inside LibreSign
  do not change. The account can still open its documents in LibreSign.

The policy only affects results that come from LibreSign. A PDF stored in the
user's files can still be found through other search providers, such as Files.

Nextcloud can also limit which search providers are available, through the
``unified_search.providers_allowed`` setting of the ``core`` app. LibreSign
stays hidden when that setting excludes it, even if this policy is enabled.
