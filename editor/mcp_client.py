#!/usr/bin/env python3
"""Minimal stdio JSON-RPC client for the zabaglione MZ-2500 MCP server."""
import json, os, subprocess, sys

class Mcp:
    def __init__(self, rom_dir, workdir, spectate_port=0):
        server = os.environ.get('MZ2500_MCP_SERVER')
        if not server:
            raise RuntimeError(
                'MZ2500_MCP_SERVER に zabaglione MZ-2500 Web Emulator の '
                'mcp/dist/index.js のパスを設定してください')
        self.p = subprocess.Popen(
            ['node', server, '--rom-dir', rom_dir, '--workdir', workdir,
             '--spectate-port', str(spectate_port), '--boot-wait', 'none'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.id = 0
        self.call('initialize', {'protocolVersion': '2024-11-05',
                                 'capabilities': {},
                                 'clientInfo': {'name': 'editor-verify', 'version': '1'}})
        self.notify('notifications/initialized', {})
    def notify(self, method, params):
        self.p.stdin.write(json.dumps({'jsonrpc': '2.0', 'method': method,
                                       'params': params}) + '\n')
        self.p.stdin.flush()
    def call(self, method, params):
        self.id += 1
        self.p.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': self.id,
                                       'method': method, 'params': params}) + '\n')
        self.p.stdin.flush()
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError('MCP server closed')
            msg = json.loads(line)
            if msg.get('id') == self.id:
                if 'error' in msg:
                    raise RuntimeError(str(msg['error']))
                return msg['result']
    def tool(self, name, args=None):
        r = self.call('tools/call', {'name': name, 'arguments': args or {}})
        texts = [c.get('text', '') for c in r.get('content', []) if c.get('type') == 'text']
        return '\n'.join(texts)
    def close(self):
        self.p.terminate()
