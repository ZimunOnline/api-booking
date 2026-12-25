# Client libraries

| Language | Folder |
|---|---|
| TypeScript / JavaScript (Node 20+; tests need 22.18+) | [`typescript`](typescript) |
| Python 3.9+ | [`python`](python) |
| PHP 8.1+ | [`php`](php) |
| Rust | [`rust`](rust) |

The same in every client here:

- **Server-side only.** The booking API authenticates with a client secret. Never ship it in a browser or mobile app.
- Fetches and renews the access token itself; a `401` is retried once with a new token, and a `503` on a booking call once after a second.
- Every booking call carries an `Idempotency-Key`: a random one unless you pass your own. To retry safely after a lost answer, pass the same key again.
- `end_time` in availability and appointment answers includes the pause after the service. Show the customer `start_time` plus the service's `duration`.
- Show the customer the `notice` of a hold or booking ([what to show](../docs/reservations.md)).
- Recurring booking is not covered yet.

They are not published to npm, PyPI, Packagist or crates.io: install from a checkout of this repository.

## Tests

The tests run against [`testing/fake_server.py`](testing/fake_server.py), which prints its port:

```bash
python3 testing/fake_server.py 8765
```

Then, in another terminal, set `ZIMUN_TEST_URL=http://127.0.0.1:8765` and run the test command of one client. Restart the server between clients.
