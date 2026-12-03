<?php

namespace Tests\Feature;

use Tests\TestCase;

/** OPS-12 runs without RefreshDatabase because it deliberately breaks the connection. */
class Week16HealthOutageTest extends TestCase
{
    /** OPS-12: readiness turns degraded (503) when the database is unavailable; liveness stays 200. */
    public function test_ops12_readiness_degrades_but_liveness_survives_database_outage(): void
    {
        config(['database.connections.sqlite.database' => storage_path('framework/testing/does-not-exist/missing.sqlite'), 'app.debug' => false]);
        app('db')->purge('sqlite');

        $this->getJson('/api/v1/health')->assertStatus(503)->assertHeader('Retry-After', '30')
            ->assertJsonPath('status', 'degraded')->assertJsonPath('checks.database', 'unavailable');
        $this->getJson('/api/v1/health/live')->assertOk();
    }
}
