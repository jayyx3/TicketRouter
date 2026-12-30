# Sign-in and access: overview

One Fernhollow account opens every product in the suite. People sign in with an email and password or through their company's single sign-on. Admins manage people, roles and sites on the Team page.

---

## Single sign-on problems

Single sign-on supports SAML 2.0 and OpenID Connect. A loop back to the sign-in page usually means the email sent by the identity provider does not match the email on the Team page. Error SSO-401 means the certificate has expired: download a new one from the identity provider and upload it under Security. Keep one admin with a password, so someone can still sign in if single sign-on stops working.

---

## Two-step verification

Admins can require two-step verification for everyone. Codes come from an authenticator app. If codes are refused, the clock on the phone is often wrong, so set it to automatic. People who lost their phone can use a recovery code. Without a recovery code, an admin can reset two-step verification on the Team page. If the only admin is locked out, support must confirm who they are, which takes up to one working day.

---

## Roles and permissions

The roles are Owner, Admin, Manager, Staff and Viewer. A role applies to every site unless it is limited to certain sites. Someone who sees You do not have access needs a role for that product and that site. Role changes take effect at the next sign-in. Only an Owner can change another Owner. Custom roles are part of the Enterprise plan.

---

## Password resets and locked accounts

Reset links are valid for one hour and only the newest one works. An account locks for 30 minutes after ten wrong passwords. If the email does not arrive, check the spam folder and whether the company requires single sign-on, since passwords are then turned off.

---

## Removing people who have left

Deactivate a person on the Team page to sign them out everywhere at once. Their work and history are kept. If your company uses automatic provisioning (SCIM), remove the person in the identity provider, because changes made on the Team page are overwritten at the next sync.
