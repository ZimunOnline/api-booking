// ZIMUN_TEST_URL=http://127.0.0.1:PORT cargo test

use zimun_booking::{Client, Error};

fn client(secret: &str) -> Client {
    let base = std::env::var("ZIMUN_TEST_URL").expect("set ZIMUN_TEST_URL to the fake server");
    Client::with_base_url("cid_test", secret, &base)
}

fn status(error: Error) -> u16 {
    match error {
        Error::Api { status, .. } => status,
        Error::Transport(message) => panic!("{message}"),
    }
}

#[test]
fn booking_cycle() {
    let mut z = client("secret+/=test"); // first token is expired: proves the 401 refresh
    assert_eq!(z.organization().unwrap().id, "o_test");
    assert_eq!(z.services().unwrap().iter().map(|s| s.id.as_str()).collect::<Vec<_>>(), ["s1", "s2"]);
    assert_eq!(z.locations().unwrap()[0].id, "loc_1");
    let start = z.availability("s1", "2027-01-07", None, None).unwrap().slots.remove(0).start_time;
    let held = z.hold("s1", &start, None, None).unwrap();
    assert_eq!(held.reservation.kind.as_deref(), Some("reservation"));
    let booked = z.confirm(&held.hold_id, "dana@example.com", Some("Dana"), None, None).unwrap();
    assert_eq!(z.reschedule(&booked.booking_id, &start, None).unwrap().status.as_deref(), Some("rescheduled"));
    assert_eq!(z.cancel(&booked.booking_id, None).unwrap().status.as_deref(), Some("cancelled"));
    z.release_hold(&held.hold_id).unwrap();

    // one test, so the first (expired) token is certainly the one above
    assert_eq!(z.cancel("BK1", Some("busy-rust")).unwrap().status.as_deref(), Some("cancelled"));
    assert_eq!(status(client("secret+/=test").cancel("BK1", Some("conflict")).unwrap_err()), 409);
    assert_eq!(status(client("wrong").organization().unwrap_err()), 401);
}
