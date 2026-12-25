import assert from "node:assert/strict";
import { test } from "node:test";
import { ZimunClient, ZimunError } from "../src/index.ts";

const baseUrl = process.env.ZIMUN_TEST_URL!;
const client = (clientSecret = "secret+/=test") => new ZimunClient({ clientId: "cid_test", clientSecret, baseUrl });
const all = async <T>(items: AsyncIterable<T>) => {
  const out: T[] = [];
  for await (const item of items) out.push(item);
  return out;
};

test("booking cycle", async () => {
  const z = client(); // the first token is expired on the fake server: proves the 401 refresh
  assert.equal((await z.organization()).id, "o_test");
  assert.deepEqual((await all(z.services())).map((s) => s.id), ["s1", "s2"]);
  assert.deepEqual((await all(z.locations())).map((l) => l.id), ["loc_1"]);
  const slot = (await z.availability("s1", "2027-01-07")).slots[0];
  const held = await z.hold({ serviceId: "s1", appointmentTime: slot.start_time });
  assert.equal(held.kind, "reservation");
  const booked = await z.confirm({ holdId: held.hold_id, contactEmail: "dana@example.com", contactName: "Dana" });
  assert.equal((await z.reschedule(booked.booking_id, slot.start_time)).status, "rescheduled");
  assert.equal((await z.cancel(booked.booking_id)).status, "cancelled");
  assert.equal(await z.releaseHold(held.hold_id), undefined);
});

test("errors", async () => {
  await assert.rejects(client().cancel("BK1", "conflict"),
    (e: ZimunError) => e.status === 409 && e.code === "booking_conflict");
  await assert.rejects(client("wrong").organization(), (e: ZimunError) => e.status === 401 && e.code === "invalid_client" && e.detail === "Bad client credentials");
});

test("a busy write is retried", async () => {
  assert.equal((await client().cancel("BK1", "busy-ts")).status, "cancelled");
});
