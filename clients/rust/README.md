# Zimun booking client for Rust

**Server-side only:** the client secret must never reach a browser or a mobile app.

## Install

```toml
[dependencies]
zimun-booking = { path = "path/to/api-booking/clients/rust" }
```

## Use

```rust
let mut z = zimun_booking::Client::new(&std::env::var("ZIMUN_CLIENT_ID")?, &std::env::var("ZIMUN_CLIENT_SECRET")?);
let slot = z.availability("SERVICE_ID", "YYYY-MM-DD", None, None)?.slots.remove(0);
let held = z.hold("SERVICE_ID", &slot.start_time, None, None)?;
let booked = z.confirm(&held.hold_id, "dana@example.com", None, None, None)?;
z.cancel(&booked.booking_id, None)?;
```

`examples/smoke.rs` checks your credentials against your own organization: it holds a slot and releases it. Tests: `cargo test` with the [fake server](../README.md#tests).

## For AI assistants

Keep the credentials in server environment variables and call this client from server code only. Do not invent customer email addresses, confirm the slot with the person before `confirm`, and show them the returned `notice`.
