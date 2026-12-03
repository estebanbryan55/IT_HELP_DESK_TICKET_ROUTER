<?php

namespace App\Support;

/**
 * Week 16: lightweight request metrics without an external agent.
 *
 * Each API request appends one JSON line to storage/logs/perf.log
 * (route template, status, duration, DB query count and time, peak memory).
 * GET /ops/metrics and tools/load-test.mjs read the same file, so the numbers
 * in the report and the numbers on the supervisor screen come from one source.
 * No user ids, tokens, query strings, or bodies are written.
 */
class RequestMetrics
{
    public static int $queries = 0;

    public static float $queryMs = 0.0;

    private const MAX_BYTES = 20 * 1024 * 1024;

    public static function path(): string
    {
        return storage_path('logs/perf.log');
    }

    public static function reset(): void
    {
        self::$queries = 0;
        self::$queryMs = 0.0;
    }

    public static function write(array $line): void
    {
        $path = self::path();
        // Size-based rotation keeps the file bounded (one previous file kept).
        if (@filesize($path) > self::MAX_BYTES) {
            @rename($path, $path.'.1');
        }
        @file_put_contents($path, json_encode($line, JSON_UNESCAPED_SLASHES)."\n", FILE_APPEND | LOCK_EX);
    }

    /**
     * Aggregates the lines of the last $minutes. Reads at most the last 4 MB
     * so the cost of the metrics call stays bounded.
     */
    public static function summary(int $minutes): array
    {
        $since = time() - $minutes * 60;
        $lines = [];
        $path = self::path();
        $complete = true;
        if (is_file($path) && ($fh = @fopen($path, 'rb'))) {
            // Week 16 DEF-W16-01: on Windows a writer's LOCK_EX makes concurrent reads fail
            // ("Permission denied"), which turned /ops/metrics into a 500 under load.
            // Wait for a shared lock (the writer holds it for microseconds) and never fail
            // the endpoint because of the metrics file: report partial data instead.
            try {
                flock($fh, LOCK_SH);
                $size = filesize($path);
                $offset = max(0, $size - 4 * 1024 * 1024);
                fseek($fh, $offset);
                if ($offset > 0) {
                    fgets($fh); // skip the partial first line
                }
                while (($raw = fgets($fh)) !== false) {
                    $row = json_decode($raw, true);
                    if (is_array($row) && ($row['t'] ?? 0) >= $since) {
                        $lines[] = $row;
                    }
                }
            } catch (\Throwable) {
                $complete = false;
            } finally {
                flock($fh, LOCK_UN);
                fclose($fh);
            }
        }

        $routes = [];
        foreach ($lines as $row) {
            $routes[$row['m'].' '.$row['r']][] = $row;
        }
        $byRoute = array_map(fn ($rows) => self::stats($rows, $minutes), $routes);
        uasort($byRoute, fn ($a, $b) => $b['count'] <=> $a['count']);

        return ['window_minutes' => $minutes, 'complete' => $complete, ...self::stats($lines, $minutes), 'routes' => (object) array_slice($byRoute, 0, 12, true)];
    }

    private static function stats(array $rows, int $minutes): array
    {
        $durations = array_map(fn ($r) => (float) $r['ms'], $rows);
        sort($durations);
        $count = count($durations);
        $errors = count(array_filter($rows, fn ($r) => ($r['s'] ?? 0) >= 500));
        $status = [];
        foreach ($rows as $r) {
            $class = intdiv((int) $r['s'], 100).'xx';
            $status[$class] = ($status[$class] ?? 0) + 1;
        }
        ksort($status);

        return [
            'count' => $count,
            'throughput_rpm' => round($count / max(1, $minutes), 1),
            'p50_ms' => self::percentile($durations, 50),
            'p95_ms' => self::percentile($durations, 95),
            'p99_ms' => self::percentile($durations, 99),
            'max_ms' => $count ? round(end($durations), 1) : null,
            'server_error_rate' => $count ? round($errors / $count, 4) : 0.0,
            'status_classes' => (object) $status,
            'avg_db_queries' => $count ? round(array_sum(array_column($rows, 'q')) / $count, 1) : null,
        ];
    }

    /** Nearest-rank percentile on a sorted list. */
    public static function percentile(array $sorted, int $p): ?float
    {
        if ($sorted === []) {
            return null;
        }
        $rank = (int) ceil($p / 100 * count($sorted));

        return round($sorted[max(0, $rank - 1)], 1);
    }
}
