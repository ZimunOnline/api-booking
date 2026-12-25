<?php

// Live check against your own organisation: reads, then holds a slot and releases it. Sends no email.
//   ZIMUN_CLIENT_ID=... ZIMUN_CLIENT_SECRET=... php smoke.php YYYY-MM-DD

require __DIR__ . '/src/ZimunException.php';
require __DIR__ . '/src/TokenStore.php';
require __DIR__ . '/src/ZimunClient.php';

$z = new Zimun\Booking\ZimunClient(getenv('ZIMUN_CLIENT_ID'), getenv('ZIMUN_CLIENT_SECRET'));
$service = $z->services()->current();
$location = $service['location_ids'][0] ?? null;
$slot = $z->availability($service['id'], $argv[1], $location)['slots'][0];
$held = $z->hold($service['id'], $slot['start_time'], $location);
$z->releaseHold($held['hold_id']);
echo "ok: {$z->organization()['id']} {$service['id']} {$slot['start_time']} {$held['kind']}\n";
