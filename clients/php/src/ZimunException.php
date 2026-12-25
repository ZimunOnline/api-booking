<?php

declare(strict_types=1);

namespace Zimun\Booking;

/** A request the API refused. `status` is the HTTP status (0 when no answer arrived). */
final class ZimunException extends \RuntimeException
{
    public function __construct(
        public readonly int $status,
        public readonly mixed $detail,
        public readonly ?string $errorCode = null,
    ) {
        parent::__construct($status . ': ' . (is_string($detail) ? $detail : json_encode($detail)), $status);
    }
}
