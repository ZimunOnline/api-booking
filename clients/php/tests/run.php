<?php

declare(strict_types=1);

// ZIMUN_TEST_URL=http://127.0.0.1:PORT php tests/run.php

require __DIR__ . '/../src/ZimunException.php';
require __DIR__ . '/../src/TokenStore.php';
require __DIR__ . '/../src/ZimunClient.php';

use Zimun\Booking\TokenStore;
use Zimun\Booking\ZimunClient;
use Zimun\Booking\ZimunException;

function check(bool $ok, string $what): void
{
    if (!$ok) {
        fwrite(STDERR, "FAIL $what\n");
        exit(1);
    }
    echo "ok $what\n";
}

function refused(callable $call): ZimunException
{
    try {
        $call();
    } catch (ZimunException $error) {
        return $error;
    }
    check(false, 'expected a ZimunException');
}

$base = getenv('ZIMUN_TEST_URL');
$z = new ZimunClient('cid_test', 'secret+/=test', $base); // first token is expired: proves the 401 refresh
check($z->organization()['id'] === 'o_test', 'organization');
check(array_column(iterator_to_array($z->services(), false), 'id') === ['s1', 's2'], 'services, two pages');
check(array_column(iterator_to_array($z->locations(), false), 'id') === ['loc_1'], 'locations');
$slot = $z->availability('s1', '2027-01-07')['slots'][0];
$held = $z->hold('s1', $slot['start_time']);
check($held['kind'] === 'reservation', 'hold');
$booked = $z->confirm($held['hold_id'], 'dana@example.com', 'Dana');
check($z->reschedule($booked['booking_id'], $slot['start_time'])['status'] === 'rescheduled', 'reschedule');
check($z->cancel($booked['booking_id'])['status'] === 'cancelled', 'cancel');
$z->releaseHold($held['hold_id']);
$error = refused(fn () => $z->cancel('BK1', 'conflict'));
check($error->status === 409 && $error->errorCode === 'booking_conflict', 'conflict');
check(refused(fn () => (new ZimunClient('cid_test', 'wrong', $base))->organization())->status === 401, 'wrong secret');
check($z->cancel('BK1', 'busy-php')['status'] === 'cancelled', 'a busy write is retried');

$store = new class implements TokenStore {
    public ?array $saved = null;

    public function load(): ?array
    {
        return $this->saved ?? ['token' => 'tok-1', 'expires' => time() + 600]; // a stale stored token
    }

    public function save(array $token): void
    {
        $this->saved = $token;
    }
};
(new ZimunClient('cid_test', 'secret+/=test', $base, tokenStore: $store))->organization();
check($store->saved !== null && $store->saved['token'] !== 'tok-1', 'a stale stored token is replaced');
