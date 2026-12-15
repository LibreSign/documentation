..
   SPDX-FileCopyrightText: 2026 LibreCode coop and contributors
   SPDX-License-Identifier: CC-BY-3.0

External signing with a signing service (experimental)
======================================================

.. warning::

   External signing currently works only with the **synthetic CSC test
   laboratory** of unreleased LibreSign development builds. The signing
   service does not ask you to authorize the signature yourself, so the
   signature does **not** prove your personal identity. Use it only for
   testing. Your usual LibreSign signing methods are unaffected.

When this option is available
-----------------------------

The option appears in the signing screen, under **Choose how to sign this
document**, only when all of the following are true:

* the administrator enabled the LibreSign experimental features and at
  least one signing service the server can use;
* the policy that allows external signing applies to the person who sent
  the request;
* you are signed in with the Nextcloud account bound to the request, and
  the request lets you sign with a click;
* the request does not place a visible signature in the PDF, does not
  require your device location and is not part of an envelope.

Signers who confirm their identity with a code (for example an emailed
code, or a guest without a Nextcloud account) cannot use a signing service
yet. Requests that use a signature password keep the usual LibreSign
signature, because the signature password unlocks a certificate stored in
LibreSign, not one held by a signing service.

Choose the service and the certificate
--------------------------------------

#. Open the document to sign, for example from the link in the email you
   received, and select **Use a certificate from a signing service**.
#. Read the warning. While it is shown, the signature is only good for
   testing.
#. If more than one signing service is offered, choose the one that holds
   your certificate. If the service offers more than one certificate,
   choose yours. A single option is selected for you.
#. Check the certificate subject and its expiry date. **Technical
   certificate details** shows the key type and the SHA-256 fingerprint.
   No password, token or private key is shown or asked for.
#. Select **Continue to sign**. LibreSign prepares the document for the
   chosen certificate. Nothing is signed yet.

The signature format is chosen by the server, as in the usual LibreSign
signature.

Sign and follow the progress
----------------------------

Select **Sign this document**. LibreSign sends the prepared document to the
signing service once and shows the progress:

* **Ready for you to sign**: the document is prepared and was not sent yet.
* **Your signature is being processed**: the signing service has the
  document. Check the status later; do not start another signature.
* **Waiting for your approval** or **Waiting for an action at your signing
  service**: finish the step the service asks for, then check the status.
  The laboratory never asks for one.
* **Document signed successfully**: the signed PDF was saved to the request
  and LibreSign opens its validation page.
* **Signature was not approved** or **Your signing session expired**:
  nothing was signed. Select **Start another attempt**.
* **Could not complete the signature**: contact the person who sent the
  document.

Select **Check status** at any time to read the current state again. It
never signs. Leaving the page, reloading it or losing the connection does
not cancel or repeat the signature: when you come back, LibreSign shows the
same signature. Once the document was sent to the signing service, the usual
LibreSign signature stays unavailable until that signature is resolved.

If the result could not be confirmed
------------------------------------

**We could not confirm the result** means that the signing service may
already have signed even though LibreSign did not receive its answer. Do not
try to sign the document again; LibreSign will not send it a second time.
Select **Check status** later, or contact the person who sent the document
or your administrator, who can resolve the signature on the server.

If the option does not appear
-----------------------------

The experimental features may be off, the request may not meet the
conditions above, or no signing service is available for it. Use the usual
LibreSign signature or contact the person who sent the document. Changing
the page or the request address does not help: the server decides which
services and certificates you may use.

For administration and troubleshooting, see the
`administrator CSC guide <../admin_manual/csc.html>`_.
