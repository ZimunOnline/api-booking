# Zimun booking client for TypeScript

**Server-side only:** the client secret must never reach a browser or a mobile app.

## Install

First build the client in your checkout of this repository:

```bash
cd /path/to/api-booking/clients/typescript && npm install
```

Then, from your application:

```bash
npm install /path/to/api-booking/clients/typescript
```

The library needs Node 20 or later. Running its tests and `smoke.ts` needs Node 22.18 or later.

## Use

```ts
import { ZimunClient } from "zimun-booking";

const z = new ZimunClient({ clientId: process.env.ZIMUN_CLIENT_ID!, clientSecret: process.env.ZIMUN_CLIENT_SECRET! });
const { slots } = await z.availability("SERVICE_ID", "YYYY-MM-DD");
const held = await z.hold({ serviceId: "SERVICE_ID", appointmentTime: slots[0].start_time });
const booked = await z.confirm({ holdId: held.hold_id, contactEmail: "dana@example.com" });
await z.cancel(booked.booking_id);
```

`smoke.ts` checks your credentials against your own organization: it holds a slot and releases it. Tests: `npm test` with the [fake server](../README.md#tests).

## For AI assistants

Keep the credentials in server environment variables and call this client from server code only. Do not invent customer email addresses, confirm the slot with the person before `confirm`, and show them the returned `notice`.
