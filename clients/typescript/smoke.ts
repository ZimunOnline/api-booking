// Live check against your own organisation: reads, then holds a slot and releases it. Sends no email.
//   ZIMUN_CLIENT_ID=... ZIMUN_CLIENT_SECRET=... node smoke.ts YYYY-MM-DD
import { ZimunClient } from "./src/index.ts";

const z = new ZimunClient({ clientId: process.env.ZIMUN_CLIENT_ID!, clientSecret: process.env.ZIMUN_CLIENT_SECRET! });
const service = (await z.services().next()).value!;
const location = service.location_ids?.[0];
const slot = (await z.availability(service.id, process.argv[2], location)).slots[0];
const held = await z.hold({ serviceId: service.id, appointmentTime: slot.start_time, locationId: location });
await z.releaseHold(held.hold_id);
console.log("ok:", (await z.organization()).id, service.id, slot.start_time, held.kind);
