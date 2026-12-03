import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../models/ticket.dart';
import '../state/session.dart';
import '../widgets/common.dart';
import 'new_ticket_screen.dart';
import 'operations_screen.dart';
import 'ticket_detail_screen.dart';

class TicketListScreen extends StatefulWidget {
  const TicketListScreen({super.key, required this.session});

  final Session session;

  @override
  State<TicketListScreen> createState() => _TicketListScreenState();
}

class _TicketListScreenState extends State<TicketListScreen> {
  late Future<List<Ticket>> _future;
  String? _status;
  // Week 17 UAT-F01/F02: paging and search (the list used to stop at the newest 20).
  String _query = '';
  final _search = TextEditingController();
  final List<Ticket> _loaded = [];
  int _page = 1;
  int _lastPage = 1;
  int _total = 0;
  bool _loadingMore = false;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  Future<List<Ticket>> _fetch(int page) async {
    final params = {
      'status': ?_status,
      if (_query.isNotEmpty) 'q': _query,
      if (page > 1) 'page': '$page',
    };
    final qs = params.isEmpty ? '' : '?${Uri(queryParameters: params).query}';
    final json = await widget.session.api.get('/tickets$qs');
    final meta = json['meta'] as Map<String, dynamic>? ?? {};
    _page = meta['current_page'] as int? ?? page;
    _lastPage = meta['last_page'] as int? ?? page;
    _total = meta['total'] as int? ?? 0;
    return (json['data'] as List).map((e) => Ticket.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<List<Ticket>> _load() async {
    final first = await _fetch(1);
    _loaded
      ..clear()
      ..addAll(first);
    return _loaded;
  }

  Future<void> _loadMore() async {
    setState(() => _loadingMore = true);
    try {
      final next = await _fetch(_page + 1);
      if (mounted) setState(() => _loaded.addAll(next));
    } on ApiException catch (e) {
      if (mounted) showResult(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => _loadingMore = false);
    }
  }

  void _applySearch(String value) {
    _query = value.trim();
    _refresh();
  }

  // Week 15 DEF-10: an arrow body here returned the Future from setState, which
  // throws in debug builds, so "Try again" and "Refresh" did nothing.
  void _refresh() {
    setState(() {
      _future = _load();
    });
  }

  Future<void> _open(Ticket t) async {
    await Navigator.of(context).push(MaterialPageRoute(
      builder: (_) => TicketDetailScreen(session: widget.session, ticketId: t.id),
    ));
    if (mounted) _refresh();
  }

  Future<void> _create() async {
    final created = await Navigator.of(context).push<Ticket>(MaterialPageRoute(
      builder: (_) => NewTicketScreen(session: widget.session),
    ));
    if (created != null && mounted) {
      showResult(context, 'Ticket ${created.reference} submitted');
      _refresh();
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = widget.session.user!;
    final title = switch (user.role) {
      'agent' => 'My assigned tickets',
      'supervisor' => 'All tickets',
      _ => 'My tickets',
    };

    return Scaffold(
      appBar: AppBar(
        title: Text(title),
        actions: [
          // Week 16: supervisors reach health, metrics, jobs and dead letters here.
          if (user.isSupervisor)
            IconButton(
              tooltip: 'Operations',
              icon: const Icon(Icons.monitor_heart_outlined),
              onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                builder: (_) => OperationsScreen(session: widget.session),
              )),
            ),
          IconButton(tooltip: 'Refresh', icon: const Icon(Icons.refresh), onPressed: _refresh),
          PopupMenuButton<String>(
            tooltip: 'Account',
            icon: const Icon(Icons.account_circle),
            itemBuilder: (_) => [
              PopupMenuItem(enabled: false, child: Text('${user.name} (${labelOf(user.role)})')),
              const PopupMenuItem(value: 'logout', child: Text('Sign out')),
            ],
            onSelected: (_) => widget.session.signOut(),
          ),
        ],
      ),
      floatingActionButton: user.isRequester
          ? FloatingActionButton.extended(onPressed: _create, icon: const Icon(Icons.add), label: const Text('New ticket'))
          : null,
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: TextField(
                controller: _search,
                textInputAction: TextInputAction.search,
                maxLength: 60,
                decoration: InputDecoration(
                  labelText: 'Search reference or subject',
                  hintText: 'e.g. HD-2026-000003 or projector',
                  prefixIcon: const Icon(Icons.search),
                  counterText: '',
                  isDense: true,
                  border: const OutlineInputBorder(),
                  suffixIcon: _query.isEmpty
                      ? null
                      : IconButton(
                          tooltip: 'Clear search',
                          icon: const Icon(Icons.clear),
                          onPressed: () {
                            _search.clear();
                            _applySearch('');
                          },
                        ),
                ),
                onSubmitted: _applySearch,
              ),
            ),
          ),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
            child: Row(
              children: [null, 'open', 'assigned', 'in_progress', 'resolved', 'closed']
                  .map((s) => Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          label: Text(s == null ? 'All' : labelOf(s)),
                          selected: _status == s,
                          onSelected: (_) {
                            _status = s;
                            _refresh();
                          },
                        ),
                      ))
                  .toList(),
            ),
          ),
          Expanded(
            child: FutureBuilder<List<Ticket>>(
              future: _future,
              builder: (context, snap) {
                if (snap.connectionState != ConnectionState.done) return const LoadingView(label: 'Loading tickets');
                if (snap.hasError) {
                  final e = snap.error;
                  return MessageView(
                    icon: e is ApiException && e.isTransient ? Icons.cloud_off : Icons.error_outline,
                    title: 'Could not load tickets',
                    detail: e.toString(),
                    action: OutlinedButton(onPressed: _refresh, child: const Text('Try again')),
                  );
                }
                final tickets = snap.data!;
                if (tickets.isEmpty) {
                  return MessageView(
                    icon: _query.isEmpty ? Icons.inbox_outlined : Icons.search_off,
                    title: _query.isEmpty ? 'No tickets here' : 'No ticket matches "$_query"',
                    detail: _query.isNotEmpty
                        ? 'Check the reference, or search part of the subject.'
                        : user.isRequester
                            ? 'Use "New ticket" to report a problem.'
                            : 'Nothing matches this filter.',
                  );
                }
                return LayoutBuilder(builder: (context, c) {
                  final wide = c.maxWidth >= 720;
                  final more = _page < _lastPage;
                  return ListView.separated(
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
                    itemCount: tickets.length + 1,
                    separatorBuilder: (_, _) => const SizedBox(height: 8),
                    itemBuilder: (_, i) {
                      if (i == tickets.length) {
                        return Column(children: [
                          Text('Showing ${tickets.length} of $_total', style: Theme.of(context).textTheme.bodySmall),
                          if (more) ...[
                            const SizedBox(height: 8),
                            OutlinedButton.icon(
                              onPressed: _loadingMore ? null : _loadMore,
                              icon: _loadingMore
                                  ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                                  : const Icon(Icons.expand_more),
                              label: const Text('Load more'),
                            ),
                          ],
                        ]);
                      }
                      return _TicketTile(
                        ticket: tickets[i],
                        wide: wide,
                        staff: !user.isRequester,
                        onTap: () => _open(tickets[i]),
                      );
                    },
                  );
                });
              },
            ),
          ),
        ],
      ),
    );
  }
}

class _TicketTile extends StatelessWidget {
  const _TicketTile({required this.ticket, required this.wide, required this.staff, required this.onTap});

  final Ticket ticket;
  final bool wide;
  final bool staff;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final meta = '${ticket.reference} · ${labelOf(ticket.category)} · ${labelOf(ticket.priority)}'
        '${ticket.agentName != null ? ' · ${ticket.agentName}' : ''}';
    return Card(
      margin: EdgeInsets.zero,
      child: ListTile(
        onTap: onTap,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
        title: Text(ticket.subject, maxLines: 1, overflow: TextOverflow.ellipsis),
        subtitle: Text(meta, maxLines: wide ? 1 : 2, overflow: TextOverflow.ellipsis),
        trailing: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            StatusChip(ticket.status),
            if (ticket.isOverdue || ticket.escalated)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                // Week 17 CR-05: "Escalated" is internal wording; requesters see "Overdue".
                child: Text(ticket.escalated && staff ? 'Escalated' : 'Overdue',
                    style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 12)),
              ),
          ],
        ),
      ),
    );
  }
}
