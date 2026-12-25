<?php

declare(strict_types=1);

namespace Zimun\Booking;

/** Client for the booking part of the Zimun API. Server-side only: it holds a client secret. */
final class ZimunClient
{
    private ?string $token = null;
    private int $expires = 0;

    public function __construct(
        private readonly string $clientId,
        private readonly string $clientSecret,
        private readonly string $baseUrl = 'https://api.zimun.online',
        private readonly ?string $scope = null,
        private readonly int $timeout = 30,
        private readonly ?TokenStore $tokenStore = null,
    ) {
    }

    public function organization(): array
    {
        return $this->call('GET', '/organizations/me');
    }

    public function services(): \Generator
    {
        return $this->pages('/services');
    }

    public function locations(): \Generator
    {
        return $this->pages('/locations');
    }

    public function availability(string $serviceId, string $date, ?string $locationId = null, ?int $maxSlots = null): array
    {
        return $this->call('GET', '/availability', [
            'service_id' => $serviceId, 'date' => $date, 'location_id' => $locationId, 'max_slots' => $maxSlots,
        ]);
    }

    public function hold(string $serviceId, string $appointmentTime, ?string $locationId = null, ?string $idempotencyKey = null): array
    {
        return $this->write('/appointments/hold', [
            'service_id' => $serviceId, 'appointment_time' => $appointmentTime, 'location_id' => $locationId,
        ], $idempotencyKey);
    }

    public function releaseHold(string $holdId): void
    {
        $this->call('DELETE', '/holds/' . rawurlencode($holdId));
    }

    public function confirm(string $holdId, string $contactEmail, ?string $contactName = null, ?string $contactPhoneNumber = null, ?string $idempotencyKey = null): array
    {
        return $this->write('/appointments/confirm', [
            'hold_id' => $holdId, 'contact_email' => $contactEmail,
            'contact_name' => $contactName, 'contact_phone_number' => $contactPhoneNumber,
        ], $idempotencyKey);
    }

    public function reschedule(string $bookingId, string $startTime, ?string $idempotencyKey = null): array
    {
        return $this->write('/appointments/reschedule', ['booking_id' => $bookingId, 'start_time' => $startTime], $idempotencyKey);
    }

    public function cancel(string $bookingId, ?string $idempotencyKey = null): array
    {
        return $this->write('/appointments/cancel', ['booking_id' => $bookingId], $idempotencyKey);
    }

    private function pages(string $path): \Generator
    {
        $token = null;
        do {
            $page = $this->call('GET', $path, ['page_size' => 200, 'page_token' => $token]);
            foreach ($page['items'] as $item) {
                yield $item;
            }
            $token = $page['next_page_token'] ?? null;
        } while ($token);
    }

    private function write(string $path, array $body, ?string $idempotencyKey): array
    {
        $body = array_filter($body, static fn ($value) => $value !== null);

        return $this->call('POST', $path, [], $body, $idempotencyKey ?? bin2hex(random_bytes(16)));
    }

    private function accessToken(): string
    {
        if ($this->token === null && ($stored = $this->tokenStore?->load()) !== null) {
            [$this->token, $this->expires] = [$stored['token'], $stored['expires']];
        }
        if ($this->token === null || time() >= $this->expires) {
            $form = ['grant_type' => 'client_credentials'];
            if ($this->scope !== null) {
                $form['scope'] = $this->scope;
            }
            $answer = $this->send('POST', '/oauth/token', [
                'Authorization: Basic ' . base64_encode($this->clientId . ':' . $this->clientSecret),
                'Content-Type: application/x-www-form-urlencoded',
            ], http_build_query($form));
            $this->token = $answer['access_token'];
            $this->expires = time() + $answer['expires_in'] - 60;
            $this->tokenStore?->save(['token' => $this->token, 'expires' => $this->expires]);
        }

        return $this->token;
    }

    private function call(string $method, string $path, array $query = [], ?array $body = null, ?string $key = null): ?array
    {
        $url = '/api/v1' . $path;
        $query = array_filter($query, static fn ($value) => $value !== null);
        if ($query !== []) {
            $url .= '?' . http_build_query($query);
        }
        $data = $body === null ? null : json_encode($body, JSON_THROW_ON_ERROR);
        $renewed = false;
        $waited = false;
        while (true) {
            $headers = ['Authorization: Bearer ' . $this->accessToken()];
            if ($data !== null) {
                $headers[] = 'Content-Type: application/json';
            }
            if ($key !== null) {
                $headers[] = 'Idempotency-Key: ' . $key;
            }
            try {
                return $this->send($method, $url, $headers, $data);
            } catch (ZimunException $error) {
                if ($error->status === 401 && !$renewed) {
                    $renewed = true;
                    // Expire rather than forget, so a stale stored token is not loaded again.
                    $this->expires = 0;
                } elseif ($error->status === 503 && $key !== null && !$waited) {
                    $waited = true; // the API asks for a retry; the same key makes it safe
                    sleep(1);
                } else {
                    throw $error;
                }
            }
        }
    }

    private function send(string $method, string $path, array $headers, ?string $body): ?array
    {
        $curl = curl_init(rtrim($this->baseUrl, '/') . $path);
        curl_setopt_array($curl, [
            CURLOPT_CUSTOMREQUEST => $method,
            CURLOPT_HTTPHEADER => $headers,
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_TIMEOUT => $this->timeout,
        ]);
        if ($body !== null) {
            curl_setopt($curl, CURLOPT_POSTFIELDS, $body);
        }
        $raw = curl_exec($curl);
        if ($raw === false) {
            throw new ZimunException(0, curl_error($curl));
        }
        $status = curl_getinfo($curl, CURLINFO_RESPONSE_CODE);
        $payload = $raw === '' ? null : json_decode($raw, true);
        if ($status >= 400) {
            throw new ZimunException($status, $payload['detail'] ?? $payload['error_description'] ?? $payload['error'] ?? 'HTTP error',
                $payload['code'] ?? $payload['error'] ?? null);
        }

        return $payload;
    }
}
