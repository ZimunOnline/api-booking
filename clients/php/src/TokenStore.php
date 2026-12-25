<?php

declare(strict_types=1);

namespace Zimun\Booking;

/**
 * Keeps the access token between PHP requests (APCu, Redis, a file outside the web root).
 * The token is a credential: store it like one.
 */
interface TokenStore
{
    /** @return array{token: string, expires: int}|null */
    public function load(): ?array;

    /** @param array{token: string, expires: int} $token */
    public function save(array $token): void;
}
