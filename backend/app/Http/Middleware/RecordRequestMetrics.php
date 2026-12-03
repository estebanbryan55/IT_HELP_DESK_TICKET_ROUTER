<?php

namespace App\Http\Middleware;

use App\Support\RequestMetrics;
use Closure;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Context;
use Symfony\Component\HttpFoundation\Response;

/**
 * Week 16: times every API request, adds a Server-Timing header (visible in
 * the browser's network panel), and appends one line to perf.log.
 */
class RecordRequestMetrics
{
    public function handle(Request $request, Closure $next): Response
    {
        RequestMetrics::reset();
        $start = defined('LARAVEL_START') ? LARAVEL_START : microtime(true);

        $response = $next($request);

        $ms = (microtime(true) - $start) * 1000;
        $response->headers->set('Server-Timing', sprintf('app;dur=%.1f, db;dur=%.1f', $ms, RequestMetrics::$queryMs));

        if (config('helpdesk.monitoring.request_metrics')) {
            RequestMetrics::write([
                't' => time(),
                'm' => $request->method(),
                // Route template (e.g. api/v1/tickets/{ticket}) – never the concrete id or query string.
                'r' => $request->route()?->uri() ?? 'unmatched',
                's' => $response->getStatusCode(),
                'ms' => round($ms, 1),
                'q' => RequestMetrics::$queries,
                'qms' => round(RequestMetrics::$queryMs, 1),
                'mb' => round(memory_get_peak_usage(true) / 1048576, 1),
                'pid' => getmypid(),
                'cid' => Context::get('correlation_id'),
            ]);
        }

        return $response;
    }
}
