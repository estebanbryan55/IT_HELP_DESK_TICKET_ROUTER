<?php

use App\Http\Controllers\Api\AuthController;
use App\Http\Controllers\Api\HealthController;
use App\Http\Controllers\Api\IntegrationTicketController;
use App\Http\Controllers\Api\OpsController;
use App\Http\Controllers\Api\TicketController;
use App\Http\Middleware\VerifyIntegrationSignature;
use Illuminate\Support\Facades\Route;

Route::prefix('v1')->group(function () {
    // Week 15: dependency-aware readiness probe (no auth, no rate-limit cache dependency).
    Route::get('health', HealthController::class);
    // Week 16: liveness (process only) is separate from readiness (dependencies).
    Route::get('health/live', [HealthController::class, 'live']);

    Route::post('auth/login', [AuthController::class, 'login'])->middleware('throttle:login');

    Route::middleware(['auth:sanctum', 'active', 'throttle:api'])->group(function () {
        Route::get('auth/me', [AuthController::class, 'me']);
        Route::post('auth/logout', [AuthController::class, 'logout']);

        Route::get('tickets', [TicketController::class, 'index']);
        Route::post('tickets', [TicketController::class, 'store']);
        Route::get('tickets/{ticket}', [TicketController::class, 'show']);
        Route::post('tickets/{ticket}/transition', [TicketController::class, 'transition']);
        Route::post('tickets/{ticket}/assign', [TicketController::class, 'assign']);
        Route::post('tickets/{ticket}/confirm', [TicketController::class, 'confirm']);
        Route::get('agents', [TicketController::class, 'agents']);

        // Week 16: supervisor operations (metrics, jobs, dead-letter queue, summary).
        Route::prefix('ops')->group(function () {
            Route::get('metrics', [OpsController::class, 'metrics']);
            Route::get('jobs', [OpsController::class, 'jobs']);
            Route::post('jobs/{job}', [OpsController::class, 'runJob']);
            Route::get('notifications', [OpsController::class, 'notifications']);
            Route::post('notifications/{message}/retry', [OpsController::class, 'retryNotification']);
            Route::post('notifications/{message}/dismiss', [OpsController::class, 'dismissNotification']);
            Route::get('summary', [OpsController::class, 'latestSummary']);
        });
    });

    Route::post('integrations/email-gateway/tickets', [IntegrationTicketController::class, 'store'])
        ->middleware([VerifyIntegrationSignature::class, 'throttle:integration']);
});
