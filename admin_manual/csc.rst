..
   SPDX-FileCopyrightText: 2026 LibreCode coop and contributors
   SPDX-License-Identifier: CC-BY-3.0

CSC external signing (experimental)
===================================

.. warning::

   This guide covers the **unreleased experimental CSC v1 synthetic
   laboratory** on the LibreSign development branch. It does not describe a
   production-ready personal signing provider, a qualified certificate,
   CSC 2.2, or a feature available in LibreSign 13, 14, or 15.

Overview and security model
---------------------------

The administrator configures one or more external-signing *integration
instances*. An instance identifies a CSC driver, a service endpoint, an
enabled state, and optional write-only secrets. An enabled instance is not
automatically an eligible signing method. A signer must still be authorized
for a particular LibreSign signature request, and the provider must separately
authorize use of its private key.

For the initial laboratory, an operator must independently pin the **exact**
synthetic HTTPS endpoint and the **SHA-256 fingerprint** of the synthetic
signing certificate. The configured integration must match both pins, be
enabled, and have **no administrator access token or other secret**. A
shared administrative token is never evidence of the signer's consent.

Production CSC credentials remain blocked until the provider proves
individual authentication and operation-bound signature authorization
(for example, a signer-authorized SAD). Laboratory tests do not establish
certificate-path trust or the legal identity of a person.

Prerequisites
-------------

* Use a LibreSign development build containing both the external signing
  backend and signer interface. The experimental feature is disabled by
  default.
* Install the SignerPHP CSC adapter shipped with the tested application
  dependency lock. The driver catalog reports whether its adapter is
  installed; this does not imply that a provider is configured.
* Use an administrator-approved synthetic CSC test provider with a public
  **HTTPS DNS name**. Private addresses, IP-literal endpoints, local DNS
  suffixes, redirects, credentials in URLs, and query strings are not
  supported by the configured remote transport.
* The Nextcloud system configuration must **not** enable
  ``allow_local_remote_servers``, and must keep ``dns_pinning`` enabled.
  Review changes to these global security settings with the Nextcloud
  operator; do not weaken them for CSC.
* Obtain the synthetic certificate fingerprint from the controlled test
  laboratory by a separate trusted channel. It is the SHA-256 of the
  certificate as 64 hexadecimal digits; the format printed by
  ``openssl x509 -noout -fingerprint -sha256`` (uppercase, separated by
  colons) is also accepted. It is never a subject name or an identifier
  entered by the signer.

The internal loopback HTTP CSC fixture is intended for automated tests
only. It is not an operator-configurable replacement for the HTTPS endpoint
requirement.

Enable and configure the laboratory
-----------------------------------

Enable the application-level feature gate as the Nextcloud web-server user:

.. code-block:: console

   ./occ config:app:set libresign experimental_features --type boolean --value true

This **global LibreSign experimental gate** is separate from the
**enabled/disabled state of each CSC integration instance**. Both must permit
the operation. Turning off the experimental gate hides the corresponding
administrative and signer-facing experimental endpoints without affecting
traditional LibreSign signature methods.

Have the Nextcloud system operator set the exact laboratory endpoint and
certificate pin in the Nextcloud system configuration:

.. code-block:: php

   // Example entries in Nextcloud config/config.php; replace both values.
   'libresign_csc_synthetic_lab_url' => 'https://csc-lab.example.org/csc',
   'libresign_csc_synthetic_lab_certificate_sha256' => 'replace-with-the-64-hex-digit-sha256',

The examples above are **placeholders**, not usable credentials or a
trusted laboratory. They deliberately do not name a production signing
provider. The configured CSC service URL must be byte-for-byte identical
to the operator-pinned URL.

In the LibreSign administration interface, open **External signing
providers**, select the **Cloud Signature Consortium (CSC)** driver, and
create an integration with a descriptive name and the pinned HTTPS URL.
Do not supply an access token for the synthetic laboratory. Save and then
enable the instance. Each instance has its own identifier and optimistic
revision, so an administrator can manage multiple instances of one driver.

Secret handling and administrative lifecycle
--------------------------------------------

A secret field is write-only: an existing value is reported as configured,
but never returned to the browser. Leave a configured secret blank to
preserve it, enter a replacement to rotate it, or explicitly clear an
optional secret. An instance with any configured secret is **not eligible
for synthetic personal signing**.

Editing, enabling, disabling, and deleting instances use revision checks.
An HTTP 409 conflict means that another administrator changed the instance;
re-read it and apply the change again. An unresolved signing session does
not block the instance: it blocks only its own signature request. Deleting
or rotating an instance does not "clear" an uncertain signing result; use
the reconciliation command described below.

A deleted instance is tombstoned for audit; its endpoint configuration and
encrypted secrets are erased. Deleting an integration is not a way to
cancel an operation already submitted to a remote provider.

Cryptographic scope
-------------------

The experimental subset uses CSC 1.0.4.0-style credential discovery and
remote signing through SignerPHP. The certificate eligibility checks require
a currently valid X.509 certificate with an **RSA public key of at least
2,048 bits**, compatible key usage, **SHA-256**, and
**RSA PKCS#1 v1.5** signing. The tested PDF output profiles are
**PDF Basic** (``pdf-basic``) and **PAdES Baseline B-B**
(``pades-baseline-b``), subject to source PDF/DocMDP restrictions. The
server chooses the profile, as for the usual LibreSign signature; the signer
does not choose a format.

The external signature follows the profile of the usual LibreSign signature:

* **Certificate chain:** the chain returned by the provider is embedded.
* **Signer name and email:** the name comes from the certificate. The email
  comes from the certificate, from the signer's account or from the
  invitation, in this order. The account that is logged in is only used when
  it is the invited signer.
* **DocMDP:** the first signature certifies the document with the level of
  the request. Later signatures never certify.
* **Timestamp (TSA):** when a timestamp authority is configured, a document
  timestamp is added after the signature, and the document is not published
  without it. The server must be able to run the ``openssl`` program.

* **Visible signature:** a signer with one visible signature element gets the
  same stamp, background and drawing as the usual signature, following the
  signature stamp policy. The date in the stamp is the moment of the
  preparation. The address and browser of the signer are recorded at the
  same moment, when the policy allows collecting them.

* **Footer:** the first signature adds the same footer as the usual signature,
  following the footer policy. A document that already has a signature is not
  changed. If the policy or the signers of the request change before the
  signature is requested, the signer prepares the document again. Without
  Java or PDFtk, the document is signed without the footer and the Nextcloud
  log has a warning.

The external signature cannot publish envelopes. Signers with more than one visible signature element or a
required device location, and envelopes or documents inside one, are not
offered external signing, and the server refuses it for them.

These constraints are the *implemented laboratory subset*, not a statement
of full CSC conformance, trust-chain validation, long-term validation,
PAdES B-T/B-LT/B-LTA support, or provider-specific authorization.

Sessions, recovery and uncertain results
----------------------------------------

LibreSign stores the authorized signing session on the server. Its
identity, SignRequest, document revision, certificate, and integration
cannot be substituted by the browser. The relevant states include
preparation, authorization pending, ready, signing pending, signature
received, completing, completed, rejected, expired, failed, and uncertain.

A new HTTP request or PHP process may resume an existing permitted session
after **fresh signer verification**. If a remote ``signHash`` call times out
after it could have been submitted, LibreSign must treat the result as
**uncertain**. An expired lease or a failed HTTP response does not prove
that the provider did not sign. Do not automatically resubmit the
private-key operation, delete the session, or tell the signer to start again.

On a confirmed result, LibreSign must validate the final PDF cryptographically,
check the exact source revision and earlier signatures/DocMDP restrictions,
and publish the result to the original request at most once before showing
success. An uncertain result requires operator/provider reconciliation,
not a "retry" of the private-key operation.

Inspect and resolve sessions with ``occ``:

.. code-block:: console

   # List unresolved submissions and closed ones still holding their signer
   ./occ libresign:external-signing:reconcile
   # Inspect one session and print its current revision
   ./occ libresign:external-signing:reconcile <session-id>
   # Close it at that revision; the signature is never submitted again
   ./occ libresign:external-signing:reconcile <session-id> --abandon=<revision>
   # Let the signer of a closed submission start a new external signature
   ./occ libresign:external-signing:reconcile <session-id> --release-signer=<revision>

Confirm with the provider that nothing was signed before releasing the
signer. Expired preparations and sessions of deleted requests are cleaned up
by a background job.

Troubleshooting and validation
------------------------------

* **No CSC option:** check the global feature gate, the external signing
  policy of the person who sent the request, driver availability,
  integration enabled state, exact operator pin and empty synthetic secret
  set. An enabled CSC integration that cannot be offered leaves the warning
  ``CSC integration cannot be offered to signers`` with its reason in the
  Nextcloud log. The signer must be signed in with the account bound to the
  request and sign with a click, with at most one visible signature
  element, no required device location and no envelope. Traditional LibreSign
  methods remain available.
* **No eligible certificate:** check expiry, RSA key size, signing key
  usage, fingerprint pin and laboratory discovery response. Do not
  loosen the certificate checks simply to make the credential appear.
* **Visible signature could not be created:** the Nextcloud log has the
  reason, for example a stamp template that is no longer supported, or
  ``hb-shape`` and ``fribidi`` missing on the server, which names in scripts
  such as Arabic need. Nothing was sent to the signing service.
* **Footer could not be created:** the Nextcloud log has the reason, for
  example a footer template that is no longer supported. Nothing was sent to
  the signing service.
* **Document too large:** external signing accepts PDF files up to 4 MiB,
  before and after the footer is added. Adding the footer can make some PDF
  files much larger, mainly those with compressed object streams. In that
  case, the Nextcloud log has both sizes.
* **Timestamp service not available:** the Nextcloud log has the reason. If
  the warning says that nothing was sent to the signing service, check the
  timestamp URL and that PHP can run ``openssl``. If the signature was
  already received, it is kept: fix the service and ask the signer to select
  **Finish signing**. If you turn the timestamp off meanwhile, the document
  is published without one.
* **Document that cannot be timestamped:** the structure of the PDF or of its
  earlier signatures does not allow it. Ask for another PDF. If the timestamp
  was turned on after the provider had signed, the attempt ends and the
  signer may start again.
* **HTTP 409 on administration:** refresh the instance revision and
  check for unresolved sessions; do not force deletion.
* **Pending or uncertain:** inspect the server-side session state and
  the test provider's operation ledger. Do not call ``signHash`` again
  merely because a browser or worker timed out.
* **PDF rejected:** check document revision, earlier PDF signatures,
  DocMDP permissions and the cryptographic validator output before
  permitting a publication or success notification.

The source tests for the experimental laboratory use synthetic certificates,
CSC fixtures, real SignerPHP PDF preparation/completion and cryptographic
validation. For release acceptance, additionally run a disposable
Nextcloud end-to-end test with an authenticated signer, an invited guest,
PDF Basic and PAdES B-B, concurrent requests, and restart/reconciliation.
Test data, database, Nextcloud configuration and storage must be isolated
from production. Automated laboratory interoperability **does not**
homologate a real CSC provider.

See the `external signing guide for signers <../user_manual/external_signing.html>`_.
