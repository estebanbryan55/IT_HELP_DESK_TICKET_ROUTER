<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Model;

/** Week 16: daily support summary for supervisors (counts only, no ticket text). */
#[Fillable(['date', 'trigger', 'data'])]
class SupportSummary extends Model
{
    protected function casts(): array
    {
        return [
            'date' => 'date',
            'data' => 'array',
        ];
    }
}
