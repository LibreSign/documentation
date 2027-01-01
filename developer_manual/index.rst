.. SPDX-FileCopyrightText: 2026 LibreCode coop and contributors
.. SPDX-License-Identifier: CC-BY-3.0

.. _dev-index:

Developer manual
================

Thank you for your interest in contributing to LibreSign.

This manual is the canonical source for durable LibreSign developer knowledge.
Repository-local guidance may point here for architecture, environment, testing
and contribution workflows instead of duplicating those topics.

Start here
----------

- :doc:`architecture` — understand the application boundaries and code map.
- :doc:`error-handling` — handle exceptions, statuses and errors safely.
- :doc:`getting-started/development-environment/index` — prepare a development
  runtime.
- :doc:`development-workflow` — follow work from an issue to a reviewed pull
  request.
- :doc:`dependency-updates` — maintain vendored Composer libraries and the
  3rdparty submodule across repositories.
- :doc:`community-governance` — understand the community roles, how to
  become a reviewer and the review policy.
- :doc:`getting-started/tests` — choose and run the appropriate validation.
- :doc:`api/index` — work with the public API.
- :doc:`integration/index` — choose an integration architecture for an existing system.
- :doc:`webhooks/index` — configure webhook subscriptions for signing workflows.
- :doc:`translation` — contribute translations and document source-string context.
- :doc:`release-process` — maintain and publish releases.

There are many ways to help the project:

- Write code or fix bugs.
- Test and reproduce reported issues.
- Improve the documentation.
- Translate to other languages.
- Help improve security and privacy.
- Give LibreSign a star on
  `GitHub <https://github.com/LibreSign/libresign>`_.

You can also support LibreSign through
`GitHub Sponsors <https://github.com/sponsors/LibreSign/>`_.

For professional services or partnerships,
`contact us <https://libresign.coop/#contact>`_.

.. toctree::
   :maxdepth: 2
   :hidden:

   prologue/index
   architecture
   architecture/policy-workbench
   error-handling
   getting-started/index
   development-workflow
   dependency-updates
   community-governance
   api/index
   integration/index
   webhooks/index
   translation
   requesting-features
   release-process
