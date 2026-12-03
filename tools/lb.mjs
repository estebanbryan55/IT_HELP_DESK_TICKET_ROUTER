#!/usr/bin/env node
// Week 16: minimal round-robin HTTP proxy that stands in for nginx + php-fpm
// in the "staging-like" environment B. PHP's built-in server handles one
// request at a time per process on Windows, so B runs several PHP processes
// behind this proxy. Adds the X-Forwarded-For/Proto headers a real reverse
// proxy would send.
//
//   node tools/lb.mjs 8026 8131 8132 8133 8134
import http from 'node:http';

const [listen, ...upstreams] = process.argv.slice(2).map(Number);
let next = 0;
const agent = new http.Agent({ keepAlive: true, maxSockets: 64 });

http.createServer((req, res) => {
  const port = upstreams[next++ % upstreams.length];
  const proxied = http.request({
    host: '127.0.0.1', port, method: req.method, path: req.url, agent,
    headers: { ...req.headers, 'x-forwarded-for': req.socket.remoteAddress, 'x-forwarded-proto': 'http' },
  }, (up) => {
    res.writeHead(up.statusCode, up.headers);
    up.pipe(res);
  });
  proxied.on('error', () => {
    if (!res.headersSent) res.writeHead(502, { 'content-type': 'application/json' });
    res.end('{"message":"Upstream unavailable."}');
  });
  req.pipe(proxied);
}).listen(listen, '127.0.0.1', () => console.log(`lb :${listen} -> ${upstreams.join(', ')}`));
