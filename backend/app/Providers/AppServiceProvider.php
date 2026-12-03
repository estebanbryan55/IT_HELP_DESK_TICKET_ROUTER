<?php

namespace App\Providers;

use App\Services\Notifications\HttpNotificationGateway;
use App\Services\Notifications\LogNotificationGateway;
use App\Services\Notifications\NotificationGateway;
use App\Services\RetryPolicy;
use App\Support\RequestMetrics;
use Illuminate\Cache\RateLimiting\Limit;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\RateLimiter;
use Illuminate\Support\Facades\URL;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    /**
     * Register any application services.
     */
    public function register(): void
    {
        // Week 16: notification delivery driver and bounded retry policy come from config.
        $this->app->singleton(NotificationGateway::class, fn () => config('helpdesk.notifications.driver') === 'http'
            ? new HttpNotificationGateway
            : new LogNotificationGateway);
        $this->app->singleton(RetryPolicy::class, fn () => RetryPolicy::fromConfig());
    }

    /**
     * Bootstrap any application services.
     */
    public function boot(): void
    {
        if (config('security.require_https')) {
            URL::forceScheme('https');
        }

        // Brute-force protection: per email+IP and per IP.
        RateLimiter::for('login', fn (Request $request) => [
            Limit::perMinute(5)->by(strtolower((string) $request->input('email')).'|'.$request->ip()),
            Limit::perMinute(20)->by($request->ip()),
        ]);

        RateLimiter::for('api', fn (Request $request) => Limit::perMinute(120)->by($request->user()?->id ?: $request->ip()));

        // Week 16: count queries per request for perf.log and the Server-Timing header.
        DB::listen(function ($query) {
            RequestMetrics::$queries++;
            RequestMetrics::$queryMs += $query->time;
        });

        RateLimiter::for('integration', fn (Request $request) => Limit::perMinute(60)->by((string) $request->header('X-Key-Id')));
    }
}
