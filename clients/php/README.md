# Zimun booking client for PHP

**Server-side only:** the client secret must never reach a browser or a mobile app.

## Install

Require the three files in `src/`, or use Composer. Composer needs a `composer.json` in your project; if there is none, create it with `composer init`.

```bash
composer config repositories.zimun path /path/to/api-booking/clients/php
composer require zimun/booking:@dev
```

PHP starts fresh on every web request. Pass a `TokenStore` (`tokenStore:`) so the token is reused; without one each request asks for a new token and a busy site hits the token rate limit.

## Use

```php
$z = new Zimun\Booking\ZimunClient(getenv('ZIMUN_CLIENT_ID'), getenv('ZIMUN_CLIENT_SECRET'));
$slot = $z->availability('SERVICE_ID', 'YYYY-MM-DD')['slots'][0];
$held = $z->hold('SERVICE_ID', $slot['start_time']);
$booked = $z->confirm($held['hold_id'], 'dana@example.com');
$z->cancel($booked['booking_id']);
```

`smoke.php` checks your credentials against your own organization: it holds a slot and releases it. Tests: `php tests/run.php` with the [fake server](../README.md#tests).

## For AI assistants

Keep the credentials in server environment variables and call this client from server code only. Do not invent customer email addresses, confirm the slot with the person before `confirm`, and show them the returned `notice`.
