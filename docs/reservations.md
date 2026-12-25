# Prices and reservations

The legal wording is in Zimun's Terms (Part C, Section 13 (2)). This page describes behaviour only; the German original is the only binding text: <https://zimun.online/en/tc>. The API guide is at <https://zimun.online/en/documents/api/guide>.

- Every hold and booking made over the API is an appointment reservation (see the Terms reference above).
- Every hold and booking answer carries `kind: "reservation"`, `contract: "on_site"` and `notice`. When the service or resource has a fixed price above zero (`price_state: "exact"`) it also carries `price_cents`, `currency` and `price_label`.
- The customer sees no Zimun screen on the API route, so **your interface must show the `notice` text to the customer**, complete and faithful, at the latest with the booking result. Today the `notice` is German text for every organization. A translation must also be complete and faithful. On a single booking Zimun emails the customer a reservation notice; a series confirm sends none. Rescheduling and cancelling a booking over the API also email the customer.
- Zimun takes no online payment on this route. The confirm request has optional `terms_and_conditions_accepted` fields; they are not required.
