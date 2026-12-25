// Client for the booking part of the Zimun API. Server-side only: it holds a client secret.

export interface Reservation {
  kind?: string | null;
  contract?: string | null;
  notice?: string | null;
  price_cents?: number | null;
  currency?: string | null;
  price_label?: string | null;
}
export interface Organization { id: string; name?: string | null; timezone?: string | null; locale?: string | null }
export interface Service {
  id: string;
  name?: string | null;
  duration?: number | null;
  pause_duration?: number | null;
  location_ids?: string[] | null;
  price_cents?: number | null;
  price_state?: string;
}
export interface Location { id: string; name?: string | null; timezone?: string | null }
export interface Slot { start_time: string; end_time: string; blocking_end_time: string }
export interface Availability { service_id: string; date: string; slots: Slot[]; location_id?: string | null }
export interface Hold extends Reservation { hold_id: string; expires_at: string; appointment_id: string }
export interface Booking extends Reservation { status: string; appointment_id: string; booking_id: string }
export interface Appointment {
  id: string;
  booking_id?: string | null;
  status?: string | null;
  start_time?: string | null;
  end_time?: string | null;
  blocking_end_time: string | null;
  appointment_duration?: string | null;
}
export interface Options { clientId: string; clientSecret: string; baseUrl?: string; scope?: string; timeoutMs?: number }

export class ZimunError extends Error {
  status: number;
  detail: unknown;
  code: string | undefined;
  constructor(status: number, detail: unknown, code?: string) {
    super(`${status}: ${typeof detail === "string" ? detail : JSON.stringify(detail)}`);
    this.name = "ZimunError";
    this.status = status;
    this.detail = detail;
    this.code = code;
  }
}

export class ZimunClient {
  #options: Options;
  #base: string;
  #token: string | undefined;
  #expires = 0;
  #pending: Promise<string> | undefined;

  constructor(options: Options) {
    if (typeof (globalThis as { window?: unknown }).window !== "undefined") {
      throw new Error("zimun-booking must run on a server: the client secret would be public in a browser");
    }
    this.#options = options;
    this.#base = (options.baseUrl ?? "https://api.zimun.online").replace(/\/+$/, "");
  }

  organization(): Promise<Organization> {
    return this.#call("GET", "/organizations/me");
  }
  services(): AsyncGenerator<Service> {
    return this.#pages<Service>("/services");
  }
  locations(): AsyncGenerator<Location> {
    return this.#pages<Location>("/locations");
  }
  availability(serviceId: string, date: string, locationId?: string, maxSlots?: number): Promise<Availability> {
    return this.#call("GET", "/availability", { query: {
      service_id: serviceId, date, location_id: locationId, max_slots: maxSlots?.toString(),
    } });
  }

  hold(input: { serviceId: string; appointmentTime: string; locationId?: string }, idempotencyKey?: string): Promise<Hold> {
    return this.#write("/appointments/hold", {
      service_id: input.serviceId, appointment_time: input.appointmentTime, location_id: input.locationId,
    }, idempotencyKey);
  }
  async releaseHold(holdId: string): Promise<void> {
    await this.#call("DELETE", `/holds/${encodeURIComponent(holdId)}`);
  }
  confirm(
    input: { holdId: string; contactEmail: string; contactName?: string; contactPhoneNumber?: string },
    idempotencyKey?: string,
  ): Promise<Booking> {
    return this.#write("/appointments/confirm", {
      hold_id: input.holdId, contact_email: input.contactEmail,
      contact_name: input.contactName, contact_phone_number: input.contactPhoneNumber,
    }, idempotencyKey);
  }
  reschedule(bookingId: string, startTime: string, idempotencyKey?: string): Promise<Appointment> {
    return this.#write("/appointments/reschedule", { booking_id: bookingId, start_time: startTime }, idempotencyKey);
  }
  cancel(bookingId: string, idempotencyKey?: string): Promise<Appointment> {
    return this.#write("/appointments/cancel", { booking_id: bookingId }, idempotencyKey);
  }

  async *#pages<T>(path: string): AsyncGenerator<T> {
    let token: string | undefined;
    do {
      const page: { items: T[]; next_page_token?: string | null } =
        await this.#call("GET", path, { query: { page_size: "200", page_token: token } });
      yield* page.items;
      token = page.next_page_token ?? undefined;
    } while (token);
  }

  #write<T>(path: string, body: object, idempotencyKey?: string): Promise<T> {
    return this.#call("POST", path, { body, key: idempotencyKey ?? crypto.randomUUID() });
  }

  // One token request at a time, however many calls are waiting for it.
  #accessToken(): Promise<string> {
    this.#pending ??= this.#freshToken().finally(() => (this.#pending = undefined));
    return this.#pending;
  }

  async #freshToken(): Promise<string> {
    if (!this.#token || Date.now() >= this.#expires) {
      const form = new URLSearchParams({ grant_type: "client_credentials" });
      if (this.#options.scope) form.set("scope", this.#options.scope);
      const basic = Buffer.from(`${this.#options.clientId}:${this.#options.clientSecret}`).toString("base64");
      const answer = await this.#send<{ access_token: string; expires_in: number }>("/oauth/token", {
        method: "POST",
        headers: { Authorization: `Basic ${basic}`, "Content-Type": "application/x-www-form-urlencoded" },
        body: form.toString(),
      });
      this.#token = answer.access_token;
      this.#expires = Date.now() + (answer.expires_in - 60) * 1000;
    }
    return this.#token;
  }

  async #call<T>(
    method: string,
    path: string,
    extra: { query?: Record<string, string | undefined>; body?: object; key?: string } = {},
  ): Promise<T> {
    const query = new URLSearchParams();
    for (const [name, value] of Object.entries(extra.query ?? {})) if (value !== undefined) query.set(name, value);
    const url = `/api/v1${path}${query.size ? `?${query}` : ""}`;
    let renewed = false;
    let waited = false;
    for (;;) {
      const token = await this.#accessToken();
      const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
      if (extra.body) headers["Content-Type"] = "application/json";
      if (extra.key) headers["Idempotency-Key"] = extra.key;
      try {
        return await this.#send<T>(url, { method, headers, body: extra.body && JSON.stringify(extra.body) });
      } catch (error) {
        if (!(error instanceof ZimunError)) throw error;
        if (error.status === 401 && !renewed) {
          renewed = true;
          if (this.#token === token) this.#token = undefined;
        } else if (error.status === 503 && extra.key && !waited) {
          waited = true; // the API asks for a retry; the same key makes it safe
          await new Promise((resolve) => setTimeout(resolve, 1000));
        } else {
          throw error;
        }
      }
    }
  }

  async #send<T>(path: string, init: RequestInit): Promise<T> {
    const response = await fetch(this.#base + path, {
      ...init, signal: AbortSignal.timeout(this.#options.timeoutMs ?? 30_000),
    });
    const text = await response.text();
    let payload: any;
    try {
      payload = text ? JSON.parse(text) : undefined;
    } catch {
      payload = undefined;
    }
    if (!response.ok) {
      throw new ZimunError(response.status, payload?.detail ?? payload?.error_description ?? payload?.error ?? response.statusText,
        payload?.code ?? payload?.error);
    }
    return payload as T;
  }
}
