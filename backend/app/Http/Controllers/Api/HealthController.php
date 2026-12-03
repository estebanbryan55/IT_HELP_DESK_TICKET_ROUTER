<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Models\JobRun;
use App\Models\OutboxMessage;
use Illuminate\Http\JsonResponse;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;
use RuntimeException;
use Throwable;

/**
 * Week 16: liveness and readiness are separate (Topic 3).
 *
 *  GET /health/live  the PHP process answers. No dependency is touched, so a
 *                    database outage never makes the platform restart the app.
 *  GET /health       readiness: can this instance serve users now?
 *                    "database" and "cache" are critical (503 when down);
 *                    "scheduler" and "notifications" only add warnings:
 *                    they need an operator, but users can still work.
 *
 * Only ok/unavailable/warn words and small counts are returned: never error
 * text, framework versions, paths, or hostnames.
 */
class HealthController extends Controller
{
    public function live(): JsonResponse
    {
        return response()->json(['status' => 'alive']);
    }

    public function __invoke(): JsonResponse
    {
        $started = microtime(true);
        $checks = [];

        $checks['database'] = $this->probe('database', fn () => DB::select('select 1'));
        $checks['cache'] = $this->probe('cache', function () {
            Cache::put('health-probe', 1, 10);
            if ((int) Cache::get('health-probe') !== 1) {
                throw new RuntimeException('cache read-back failed');
            }
        });

        $warnings = [];
        if ($checks['database'] === 'ok') {
            try {
                $last = JobRun::max('finished_at');
                $stale = (int) config('helpdesk.monitoring.scheduler_stale_minutes');
                $checks['scheduler'] = $last && now()->diffInMinutes($last, true) <= $stale ? 'ok' : 'stale';
                $dead = OutboxMessage::where('status', OutboxMessage::DEAD_LETTER)->count();
                $checks['notifications'] = $dead === 0 ? 'ok' : 'attention';
                if ($dead > 0) {
                    $warnings[] = "{$dead} notification(s) need manual review";
                }
                if ($checks['scheduler'] !== 'ok') {
                    $warnings[] = 'no automation job finished recently';
                }
            } catch (Throwable) {
                // Older schema (e.g. code rolled forward before migrating): report, do not fail readiness.
                $checks['scheduler'] = 'unknown';
            }
        }

        $ready = $checks['database'] === 'ok' && $checks['cache'] === 'ok';

        return response()->json([
            // "status" keeps the Week 15 contract (ok | degraded); operator warnings are separate
            // so a stale scheduler never takes a healthy instance out of the load balancer.
            'status' => $ready ? 'ok' : 'degraded',
            'release' => (string) config('helpdesk.release'),
            'checks' => $checks,
            'warnings' => $warnings,
            'duration_ms' => (int) round((microtime(true) - $started) * 1000),
        ], $ready ? 200 : 503, $ready ? [] : ['Retry-After' => '30']);
    }

    private function probe(string $name, callable $fn): string
    {
        try {
            $fn();

            return 'ok';
        } catch (Throwable $e) {
            Log::error("health.{$name}_unavailable", ['exception' => $e::class]);

            return 'unavailable';
        }
    }
}
