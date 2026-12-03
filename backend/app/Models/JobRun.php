<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Model;

/** Week 16: one execution of an automation job (scheduled or manual). */
#[Fillable(['job', 'trigger', 'status', 'stats', 'started_at', 'finished_at', 'duration_ms', 'correlation_id'])]
class JobRun extends Model
{
    public $timestamps = false;

    protected function casts(): array
    {
        return [
            'stats' => 'array',
            'started_at' => 'datetime',
            'finished_at' => 'datetime',
            'duration_ms' => 'integer',
        ];
    }
}
