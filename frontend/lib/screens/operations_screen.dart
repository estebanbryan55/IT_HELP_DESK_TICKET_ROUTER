import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../models/ticket.dart';
import '../state/session.dart';
import '../widgets/common.dart';

/// Week 16: supervisor operations view. Shows the readiness check, request
/// metrics from perf.log, automation job runs, and the dead-letter queue with
/// the two manual actions (retry after fixing the cause, or dismiss with a note).
class OperationsScreen extends StatefulWidget {
  const OperationsScreen({super.key, required this.session});

  final Session session;

  @override
  State<OperationsScreen> createState() => _OperationsScreenState();
}

class _OpsData {
  _OpsData(this.health, this.metrics, this.jobs, this.deadLetters);

  final Map<String, dynamic> health;
  final Map<String, dynamic> metrics;
  final List<Map<String, dynamic>> jobs;
  final List<Map<String, dynamic>> deadLetters;
}

class _OperationsScreenState extends State<OperationsScreen> {
  // Week 16 UX-W16-01: the last good data stays on screen while a refresh runs
  // (first version replaced the whole screen with a spinner after every action).
  _OpsData? _data;
  Object? _error;
  DateTime? _loadedAt;
  bool _loading = false;
  String? _busy;

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  Future<_OpsData> _load() async {
    final api = widget.session.api;
    // /health answers 503 when degraded; show that state instead of failing the whole screen.
    Map<String, dynamic> health;
    try {
      health = await api.get('/health');
    } on ApiException catch (e) {
      if (e.kind != ApiErrorKind.unavailable) rethrow;
      health = {'status': 'degraded', 'checks': <String, dynamic>{}, 'warnings': <dynamic>[]};
    }
    final results = await Future.wait([
      api.get('/ops/metrics'),
      api.get('/ops/jobs'),
      api.get('/ops/notifications?status=dead_letter'),
    ]);
    List<Map<String, dynamic>> rows(Map<String, dynamic> j) =>
        (j['data'] as List).map((e) => e as Map<String, dynamic>).toList();
    return _OpsData(health, results[0], rows(results[1]), rows(results[2]));
  }

  Future<void> _refresh() async {
    setState(() => _loading = true);
    try {
      final data = await _load();
      if (!mounted) return;
      setState(() {
        _data = data;
        _error = null;
        _loadedAt = DateTime.now();
      });
    } catch (e) {
      if (mounted) setState(() => _error = e);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _act(String label, Future<void> Function() action) async {
    setState(() => _busy = label);
    try {
      await action();
      if (mounted) showResult(context, '$label done');
    } on ApiException catch (e) {
      if (mounted) showResult(context, e.message, error: true);
    } finally {
      if (mounted) {
        setState(() => _busy = null);
        await _refresh();
      }
    }
  }

  Future<void> _runJob(String job) => _act('Run ${labelOf(job.replaceAll('-', '_'))}', () async {
        await widget.session.api.post('/ops/jobs/$job');
      });

  Future<void> _retry(Map<String, dynamic> m) => _act('Retry', () async {
        await widget.session.api.post('/ops/notifications/${m['id']}/retry');
      });

  Future<void> _dismiss(Map<String, dynamic> m) async {
    final controller = TextEditingController();
    final note = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Dismiss notification'),
        content: TextField(
          controller: controller,
          autofocus: true,
          maxLength: 200,
          decoration: const InputDecoration(labelText: 'Resolution note', helperText: 'At least 5 characters'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, controller.text.trim()), child: const Text('Dismiss')),
        ],
      ),
    );
    if (note == null) return;
    if (note.length < 5) {
      if (mounted) showResult(context, 'Explain the resolution in at least 5 characters.', error: true);
      return;
    }
    await _act('Dismiss', () async {
      await widget.session.api.post('/ops/notifications/${m['id']}/dismiss', {'note': note});
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Operations'),
        actions: [IconButton(tooltip: 'Refresh', icon: const Icon(Icons.refresh), onPressed: _refresh)],
      ),
      body: Builder(
        builder: (context) {
          final d = _data;
          if (d == null) {
            if (_error == null) return const LoadingView(label: 'Loading operations');
            return MessageView(
              icon: Icons.error_outline,
              title: 'Could not load operations data',
              detail: _error.toString(),
              action: OutlinedButton(onPressed: _refresh, child: const Text('Try again')),
            );
          }
          return LayoutBuilder(builder: (context, c) {
            final wide = c.maxWidth >= 900;
            final cards = [
              _healthCard(d.health),
              _metricsCard(d.metrics),
              _jobsCard(d.jobs),
              _deadLetterCard(d.deadLetters),
            ];
            return ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_busy != null || _loading) const LinearProgressIndicator(),
                if (_error != null) _staleBanner(),
                ..._alerts(d.metrics),
                if (wide)
                  Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Expanded(child: Column(children: [cards[0], cards[1]])),
                    const SizedBox(width: 12),
                    Expanded(child: Column(children: [cards[2], cards[3]])),
                  ])
                else
                  ...cards,
              ],
            );
          });
        },
      ),
    );
  }

  /// Refresh failed but older data exists: say so, show its age, offer a retry.
  Widget _staleBanner() {
    final scheme = Theme.of(context).colorScheme;
    final t = _loadedAt;
    final age = t == null ? '' : ' Showing data from ${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}.';
    return Card(
      color: scheme.secondaryContainer,
      child: ListTile(
        leading: const Icon(Icons.cloud_off),
        title: const Text('Could not refresh operations data'),
        subtitle: Text('$_error$age'),
        trailing: TextButton(onPressed: _loading ? null : _refresh, child: const Text('Try again')),
      ),
    );
  }

  List<Widget> _alerts(Map<String, dynamic> metrics) {
    final alerts = (metrics['alerts'] as List? ?? []).cast<String>();
    if (alerts.isEmpty) return [];
    final scheme = Theme.of(context).colorScheme;
    return [
      Card(
        color: scheme.errorContainer,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              for (final a in alerts)
                Row(children: [
                  Icon(Icons.warning_amber, color: scheme.onErrorContainer, size: 18),
                  const SizedBox(width: 8),
                  Expanded(child: Text(a, style: TextStyle(color: scheme.onErrorContainer))),
                ]),
            ],
          ),
        ),
      ),
      const SizedBox(height: 8),
    ];
  }

  Widget _section(String title, IconData icon, List<Widget> children) => Card(
        margin: const EdgeInsets.only(bottom: 12),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(children: [
                Icon(icon, size: 20),
                const SizedBox(width: 8),
                Text(title, style: Theme.of(context).textTheme.titleMedium),
              ]),
              const SizedBox(height: 12),
              ...children,
            ],
          ),
        ),
      );

  Widget _kv(String k, Object? v) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 2),
        child: Row(children: [
          Expanded(child: Text(k)),
          Text(v?.toString() ?? '-', style: const TextStyle(fontWeight: FontWeight.w600)),
        ]),
      );

  Widget _healthCard(Map<String, dynamic> h) {
    final checks = (h['checks'] as Map<String, dynamic>? ?? {});
    final warnings = (h['warnings'] as List? ?? []).cast<String>();
    final ok = h['status'] == 'ok';
    return _section('Readiness', ok ? Icons.check_circle_outline : Icons.report_gmailerrorred, [
      _kv('Status', ok ? 'Ready' : 'Degraded'),
      _kv('Release', h['release']),
      for (final e in checks.entries) _kv(labelOf(e.key), labelOf(e.value.toString())),
      for (final w in warnings) Text('• $w', style: TextStyle(color: Theme.of(context).colorScheme.error)),
    ]);
  }

  Widget _metricsCard(Map<String, dynamic> m) {
    final http = m['http'] as Map<String, dynamic>;
    final tickets = m['tickets'] as Map<String, dynamic>;
    final rate = ((http['server_error_rate'] as num? ?? 0) * 100).toStringAsFixed(2);
    return _section('Requests (last ${http['window_minutes']} min)', Icons.speed, [
      _kv('Requests', http['count']),
      _kv('Throughput (req/min)', http['throughput_rpm']),
      _kv('Latency p50 / p95 / p99 (ms)', '${http['p50_ms'] ?? '-'} / ${http['p95_ms'] ?? '-'} / ${http['p99_ms'] ?? '-'}'),
      _kv('Server error rate', '$rate %'),
      const Divider(),
      _kv('Open tickets', tickets['open']),
      _kv('Escalated (SLA breached)', tickets['breached_open']),
      _kv('Unassigned', tickets['unassigned_open']),
    ]);
  }

  Widget _jobsCard(List<Map<String, dynamic>> jobs) {
    return _section('Automation jobs', Icons.schedule, [
      Wrap(spacing: 8, runSpacing: 8, children: [
        for (final j in ['sla-scan', 'dispatch-notifications', 'daily-summary'])
          OutlinedButton(
            onPressed: _busy == null ? () => _runJob(j) : null,
            child: Text('Run ${j.replaceAll('-', ' ')}'),
          ),
      ]),
      const SizedBox(height: 8),
      if (jobs.isEmpty) const Text('No job has run yet. Is the scheduler running?'),
      for (final j in jobs.take(8))
        ListTile(
          dense: true,
          contentPadding: EdgeInsets.zero,
          leading: Icon(j['status'] == 'ok' ? Icons.check : Icons.close,
              color: j['status'] == 'ok' ? null : Theme.of(context).colorScheme.error),
          title: Text('${j['job']} (${j['trigger']})'),
          subtitle: Text('${j['duration_ms']} ms · ${_shortStats(j['stats'])}', maxLines: 2, overflow: TextOverflow.ellipsis),
        ),
    ]);
  }

  String _shortStats(Object? stats) {
    if (stats is! Map) return '';
    return stats.entries.where((e) => e.value != 0).map((e) => '${e.key}: ${e.value}').join(', ');
  }

  Widget _deadLetterCard(List<Map<String, dynamic>> rows) {
    return _section('Notifications needing review', Icons.mark_email_unread_outlined, [
      if (rows.isEmpty) const Text('None. Every notification was delivered or is still being retried.'),
      for (final m in rows)
        Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('${m['ticket'] ?? 'Summary'} · ${m['event']} → ${m['recipient']}',
                  style: const TextStyle(fontWeight: FontWeight.w600)),
              Text('${labelOf((m['dead_letter_reason'] ?? '').toString())} after ${m['attempts']} attempt(s)'
                  ' · ${m['last_error_code'] ?? ''}'),
              Wrap(spacing: 8, children: [
                TextButton(onPressed: _busy == null ? () => _retry(m) : null, child: const Text('Retry')),
                TextButton(onPressed: _busy == null ? () => _dismiss(m) : null, child: const Text('Dismiss')),
              ]),
            ],
          ),
        ),
    ]);
  }
}
