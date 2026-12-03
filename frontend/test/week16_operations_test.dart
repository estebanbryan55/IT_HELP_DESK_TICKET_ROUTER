// Week 16 Flutter state tests for the supervisor Operations screen. The real
// screens run against a simulated API so each monitoring state is produced on
// demand: healthy, degraded (503 readiness), alerts, dead-letter actions.
import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:helpdesk_web/main.dart';
import 'package:helpdesk_web/state/session.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

http.Response _json(int status, Object body) =>
    http.Response(jsonEncode(body), status, headers: {'content-type': 'application/json'});

final _supervisorLogin = {
  'token': 'hdr_test',
  'expires_at': '2026-11-24T08:00:00+00:00',
  'user': {'id': 6, 'name': 'Sol Supervisor', 'role': 'supervisor'},
};

Map<String, dynamic> _metrics({List<String> alerts = const []}) => {
      'http': {
        'window_minutes': 15,
        'count': 120,
        'throughput_rpm': 8.0,
        'p50_ms': 41.0,
        'p95_ms': 180.5,
        'p99_ms': 410.0,
        'server_error_rate': 0.0,
      },
      'tickets': {'open': 12, 'breached_open': 1, 'unassigned_open': 0},
      'notifications': {'sent': 30, 'dead_letter': 1},
      'alerts': alerts,
    };

final _deadLetter = {
  'id': 9,
  'event': 'ticket.assigned',
  'ticket': 'HD-2026-000042',
  'recipient': 'Nico Network',
  'status': 'dead_letter',
  'attempts': 1,
  'last_error_code': 'http_422',
  'dead_letter_reason': 'permanent_rejection',
};

MockClient _api(Map<String, FutureOr<http.Response> Function(http.Request)> routes, List<String> log) =>
    MockClient((req) async {
      final key = '${req.method} ${req.url.path.replaceFirst('/api/v1', '')}';
      log.add(key + (req.url.query.isEmpty ? '' : '?${req.url.query}'));
      final handler = routes[key];
      if (handler == null) throw StateError('Unexpected request: $key');
      return handler(req);
    });

Map<String, FutureOr<http.Response> Function(http.Request)> _routes({
  int healthStatus = 200,
  List<String> alerts = const [],
  List<Map<String, dynamic>> deadLetters = const [],
}) =>
    {
      'POST /auth/login': (_) => _json(200, _supervisorLogin),
      'GET /tickets': (_) => _json(200, {'data': []}),
      'GET /health': (_) => healthStatus == 200
          ? _json(200, {
              'status': 'ok',
              'release': '2026.11.24-w16',
              'checks': {'database': 'ok', 'cache': 'ok', 'scheduler': 'ok', 'notifications': 'attention'},
              'warnings': ['1 notification(s) need manual review'],
            })
          : _json(503, {'status': 'degraded', 'checks': {'database': 'unavailable'}}),
      'GET /ops/metrics': (_) => _json(200, _metrics(alerts: alerts)),
      'GET /ops/jobs': (_) => _json(200, {
            'data': [
              {'id': 1, 'job': 'sla-scan', 'trigger': 'scheduled', 'status': 'ok', 'duration_ms': 35, 'stats': {'scanned': 12, 'warnings': 1}},
            ]
          }),
      'GET /ops/notifications': (_) => _json(200, {'data': deadLetters}),
    };

Future<void> _openOperations(WidgetTester tester, Session session) async {
  tester.view.physicalSize = const Size(1280, 1600);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(HelpDeskApp(session: session));
  await tester.enterText(find.byType(TextFormField).at(0), 'supervisor@example.test');
  await tester.enterText(find.byType(TextFormField).at(1), 'Demo-Pass-2026!');
  await tester.tap(find.text('Sign in').last);
  await tester.pumpAndSettle();
  await tester.tap(find.byTooltip('Operations'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('OT-01 supervisor sees readiness, metrics, jobs and the empty dead-letter state', (tester) async {
    final log = <String>[];
    await _openOperations(tester, Session(client: _api(_routes(), log)));

    expect(find.text('Ready'), findsOneWidget);
    expect(find.text('2026.11.24-w16'), findsOneWidget);
    expect(find.text('41.0 / 180.5 / 410.0'), findsOneWidget);
    expect(find.text('sla-scan (scheduled)'), findsOneWidget);
    expect(find.textContaining('None. Every notification'), findsOneWidget);
    expect(log, contains('GET /ops/notifications?status=dead_letter'));
  });

  testWidgets('OT-02 degraded readiness (503) is shown instead of failing the screen', (tester) async {
    final log = <String>[];
    await _openOperations(tester, Session(client: _api(_routes(healthStatus: 503), log)));

    expect(find.text('Degraded'), findsOneWidget);
    expect(find.text('Requests (last 15 min)'), findsOneWidget);
  });

  testWidgets('OT-03 alerts from /ops/metrics are highlighted', (tester) async {
    await _openOperations(tester, Session(client: _api(_routes(alerts: ['p95 latency 950 ms is above 800 ms']), [])));

    expect(find.text('p95 latency 950 ms is above 800 ms'), findsOneWidget);
    expect(find.byIcon(Icons.warning_amber), findsOneWidget);
  });

  testWidgets('OT-04 retry sends the manual action and reloads the screen', (tester) async {
    final log = <String>[];
    final routes = _routes(deadLetters: [_deadLetter])
      ..['POST /ops/notifications/9/retry'] = (_) => _json(200, {'data': {..._deadLetter, 'status': 'pending'}});
    await _openOperations(tester, Session(client: _api(routes, log)));

    expect(find.text('HD-2026-000042 · ticket.assigned → Nico Network'), findsOneWidget);
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();

    expect(log, contains('POST /ops/notifications/9/retry'));
    expect(log.where((l) => l == 'GET /ops/metrics').length, 2, reason: 'screen reloads after the action');
    expect(find.text('Retry done'), findsOneWidget);
  });

  testWidgets('OT-05 dismiss requires a note of at least 5 characters (client and server agree)', (tester) async {
    final log = <String>[];
    final routes = _routes(deadLetters: [_deadLetter])
      ..['POST /ops/notifications/9/dismiss'] = (req) {
        final note = (jsonDecode(req.body) as Map)['note'] as String;
        return _json(200, {'data': {..._deadLetter, 'status': 'dismissed', 'resolution_note': note}});
      };
    await _openOperations(tester, Session(client: _api(routes, log)));

    await tester.tap(find.text('Dismiss').first);
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).last, 'no');
    await tester.tap(find.widgetWithText(FilledButton, 'Dismiss'));
    await tester.pumpAndSettle();
    expect(find.text('Explain the resolution in at least 5 characters.'), findsOneWidget);
    expect(log, isNot(contains('POST /ops/notifications/9/dismiss')));

    await tester.tap(find.text('Dismiss').first);
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).last, 'Mailbox closed; requester informed by phone');
    await tester.tap(find.widgetWithText(FilledButton, 'Dismiss'));
    await tester.pumpAndSettle();
    expect(log, contains('POST /ops/notifications/9/dismiss'));
  });

  testWidgets('OT-06 the Operations entry is shown to supervisors only', (tester) async {
    final routes = _routes()
      ..['POST /auth/login'] = (_) => _json(200, {
            ..._supervisorLogin,
            'user': {'id': 1, 'name': 'Sam Student', 'role': 'requester'},
          });
    await tester.pumpWidget(HelpDeskApp(session: Session(client: _api(routes, []))));
    await tester.enterText(find.byType(TextFormField).at(0), 'student@example.test');
    await tester.enterText(find.byType(TextFormField).at(1), 'Demo-Pass-2026!');
    await tester.tap(find.text('Sign in').last);
    await tester.pumpAndSettle();

    expect(find.byTooltip('Operations'), findsNothing);
  });

  testWidgets('OT-07 (UX-W16-01) a failed refresh keeps the last data and offers Try again', (tester) async {
    var healthy = true;
    final routes = _routes()
      ..['GET /ops/metrics'] = (_) => healthy
          ? _json(200, _metrics())
          : _json(503, {'message': 'The help desk service is temporarily unavailable. Please try again shortly.'});
    await _openOperations(tester, Session(client: _api(routes, [])));
    expect(find.text('41.0 / 180.5 / 410.0'), findsOneWidget);

    healthy = false;
    await tester.tap(find.byTooltip('Refresh'));
    await tester.pumpAndSettle();
    expect(find.text('Could not refresh operations data'), findsOneWidget);
    expect(find.text('41.0 / 180.5 / 410.0'), findsOneWidget, reason: 'old data stays visible');

    healthy = true;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('Could not refresh operations data'), findsNothing);
  });
}
