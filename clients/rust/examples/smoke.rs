// Live check against your own organisation: reads, then holds a slot and releases it. Sends no email.
//   ZIMUN_CLIENT_ID=... ZIMUN_CLIENT_SECRET=... cargo run --example smoke -- YYYY-MM-DD

use std::env;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut z = zimun_booking::Client::new(&env::var("ZIMUN_CLIENT_ID")?, &env::var("ZIMUN_CLIENT_SECRET")?);
    let date = env::args().nth(1).ok_or("pass a date: YYYY-MM-DD")?;
    let service = z.services()?.into_iter().next().ok_or("no service")?;
    let location = service.location_ids.as_ref().and_then(|ids| ids.first()).map(String::as_str);
    let slot = z.availability(&service.id, &date, location, None)?.slots.into_iter().next().ok_or("no free slot")?;
    let held = z.hold(&service.id, &slot.start_time, location, None)?;
    z.release_hold(&held.hold_id)?;
    println!("ok: {} {} {} {:?}", z.organization()?.id, service.id, slot.start_time, held.reservation.kind);
    Ok(())
}
