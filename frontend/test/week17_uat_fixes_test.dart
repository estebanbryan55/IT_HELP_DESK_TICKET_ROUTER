// Week 17 Flutter tests for the approved UAT fixes (docs/uat-findings.md):
// paging (UAT-F01), search (UAT-F02), escalation wording (UAT-F03, CR-05),
// and plain-language history (UAT-F04).
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:helpdesk_web/main.dart';
import 'package:helpdesk_web/models/ticket.dart';
import 'package:helpdesk_web/state/session.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

http.Response _json(int status, Object body) =>
    http.Response(jsonEncode(body), status, headers: {'content-type': 'application/json'});

Map<String, dynamic> _ticket(int id, {bool escalated = false}) => {
      'id': id,
      'reference': 'HD-2026-${id.toString().padLeft(6, '0')}',
      'category': 'network',
      'priority': 'normal',
      'status': 'assigned',
      'subject': 'Ticket number $id',
      'is_overdue': escalated,
      'escalated': escalated,
      'agent': {'id': 4, 'name': 'Nico Network'},
    };

Map<String, dynamic> _login(String role) => {
      'token': 'hdr_test',
      'expires_at': '2026-12-01T08:00:00+00:00',
      'user': {'id': 6, 'name': 'Test User', 'role': role},
    };

Future<void> _signIn(WidgetTester tester, MockClient client) async {
  tester.view.physicalSize = const Size(1280, 2400);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(HelpDeskApp(session: Session(client: client)));
  await tester.enterText(find.byType(TextFormField).at(0), 'user@example.test');
  await tester.enterText(find.byType(TextFormField).at(1), 'Demo-Pass-2026!');
  await tester.tap(find.text('Sign in').last);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('UT-01 (UAT-F01) Load more fetches the next page and shows the count', (tester) async {
    final requested = <String>[];
    final client = MockClient((req) async {
      final path = req.url.path.replaceFirst('/api/v1', '');
      if (path == '/auth/login') return _json(200, _login('supervisor'));
      requested.add(req.url.query);
      final page = int.tryParse(req.url.queryParameters['page'] ?? '1')!;
      final ids = page == 1 ? List.generate(20, (i) => 25 - i) : List.generate(5, (i) => 5 - i);
      return _json(200, {
        'data': ids.map((i) => _ticket(i)).toList(),
        'meta': {'current_page': page, 'last_page': 2, 'total': 25},
      });
    });
    await _signIn(tester, client);

    expect(find.text('Showing 20 of 25'), findsOneWidget);
    expect(find.text('Ticket number 3'), findsNothing);
    await tester.dragUntilVisible(find.text('Load more'), find.byType(ListView), const Offset(0, -300));
    await tester.tap(find.text('Load more'));
    await tester.pumpAndSettle();

    expect(requested.last, 'page=2');
    await tester.dragUntilVisible(find.text('Showing 25 of 25'), find.byType(ListView), const Offset(0, -300));
    expect(find.text('Ticket number 3'), findsOneWidget);
    expect(find.text('Load more'), findsNothing);
  });

  testWidgets('UT-02 (UAT-F02) search sends q and shows a helpful empty state', (tester) async {
    final queries = <String?>[];
    final client = MockClient((req) async {
      if (req.url.path.endsWith('/auth/login')) return _json(200, _login('supervisor'));
      final q = req.url.queryParameters['q'];
      queries.add(q);
      final data = q == null ? [_ticket(9)] : q == 'HD-2026-000003' ? [_ticket(3)] : [];
      return _json(200, {'data': data, 'meta': {'current_page': 1, 'last_page': 1, 'total': data.length}});
    });
    await _signIn(tester, client);

    await tester.enterText(find.widgetWithText(TextField, 'Search reference or subject'), 'HD-2026-000003');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(queries.last, 'HD-2026-000003');
    expect(find.text('Ticket number 3'), findsOneWidget);

    await tester.enterText(find.widgetWithText(TextField, 'Search reference or subject'), 'nothing here');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(find.text('No ticket matches "nothing here"'), findsOneWidget);

    await tester.tap(find.byTooltip('Clear search'));
    await tester.pumpAndSettle();
    expect(queries.last, isNull);
  });

  testWidgets('UT-03 (CR-05) requesters see "Overdue", staff see "Escalated"', (tester) async {
    MockClient clientFor(String role) => MockClient((req) async {
          if (req.url.path.endsWith('/auth/login')) return _json(200, _login(role));
          return _json(200, {'data': [_ticket(1, escalated: true)], 'meta': {'current_page': 1, 'last_page': 1, 'total': 1}});
        });

    await _signIn(tester, clientFor('requester'));
    expect(find.text('Overdue'), findsOneWidget);
    expect(find.text('Escalated'), findsNothing);

    await _signIn(tester, clientFor('supervisor'));
    expect(find.text('Escalated'), findsOneWidget);
  });

  test('UT-04 (UAT-F04) history uses plain language', () {
    TicketEvent ev(String action, {String? from, String? to}) =>
        TicketEvent(action: action, fromStatus: from, toStatus: to);
    expect(historyLabel(ev('created', to: 'open')), 'Ticket submitted');
    expect(historyLabel(ev('assigned', from: 'open', to: 'assigned')), 'Assigned to an agent');
    expect(historyLabel(ev('assigned', from: 'in_progress', to: 'in_progress')), 'Reassigned to another agent');
    expect(historyLabel(ev('status_changed', from: 'assigned', to: 'in_progress')), 'Work started');
    expect(historyLabel(ev('status_changed', from: 'resolved', to: 'in_progress')), 'Reopened: not fixed yet');
    expect(historyLabel(ev('status_changed', from: 'resolved', to: 'closed')), 'Confirmed fixed and closed');
    expect(historyLabel(ev('sla_breached')), 'SLA breached: escalated to supervisor');
    expect(historyLabel(ev('sla_breached'), staff: false), 'Past the target time: a supervisor is following up');
  });
}
