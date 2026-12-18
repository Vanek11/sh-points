# -*- coding: utf-8 -*-
"""Yandex Cloud Functions entry point.

YC HTTP event: {httpMethod, headers, queryParams, url, body, isBase64Encoded}
Response: {statusCode, headers, body, isBase64Encoded}
The FastAPI app (app.main.app) is called through a minimal ASGI bridge —
no extra dependencies needed.
"""
import asyncio
import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.main import app  # noqa: E402


def _headers_to_pairs(h):
    """YC headers: dict {name: value|list} or list of pairs -> ASGI pairs."""
    pairs = []
    if isinstance(h, dict):
        for name, value in (h or {}).items():
            if isinstance(value, (list, tuple)):
                for v in value:
                    pairs.append((name.encode('latin-1'), str(v).encode('latin-1')))
            else:
                pairs.append((name.encode('latin-1'), str(value).encode('latin-1')))
    elif isinstance(h, list):
        for item in h:
            try:
                pairs.append((str(item['name']).encode('latin-1'),
                              str(item['value']).encode('latin-1')))
            except Exception:
                pass
    return pairs


async def _run_asgi(scope, body_bytes):
    response = {'status': 500, 'headers': [], 'body': bytearray()}
    sent_start = []

    async def receive():
        return {'type': 'http.request', 'body': body_bytes, 'more_body': False}

    async def send(message):
        if message['type'] == 'http.response.start':
            sent_start.append(message)
            response['status'] = message['status']
            response['headers'] = list(message.get('headers') or [])
        elif message['type'] == 'http.response.body':
            response['body'].extend(message.get('body') or b'')
    await app(scope, receive, send)
    return response


def handler(event, context):
    try:
        method = (event.get('httpMethod') or 'GET').upper()
        url = event.get('url') or '/'
        path = url.split('?')[0] or '/'
        qparams = event.get('queryParams') or {}
        if isinstance(qparams, dict):
            pairs = []
            for k, v in qparams.items():
                if isinstance(v, (list, tuple)):
                    for item in v:
                        pairs.append((str(k), str(item)))
                if not v:
                    pairs.append((str(k), ''))
            else:
                pass
            query_string = '&'.join('%s=%s' % (k, v) for k, v in pairs)
        else:
            query_string = str(qparams or '')
        body = event.get('body')
        if body:
            if event.get('isBase64Encoded'):
                body_bytes = base64.b64decode(body)
            else:
                body_bytes = str(body).encode('utf-8')
        else:
            body_bytes = b''

        scope = {
            'type': 'http',
            'asgi': {'version': '3.0', 'spec_version': '2.3'},
            'http_version': '1.1',
            'method': method,
            'scheme': 'https',
            'path': path,
            'raw_path': path.encode('utf-8'),
            'query_string': query_string.encode('utf-8'),
            'root_path': '',
            'server': ('yc', 443),
            'client': (event.get('headers', {}).get('x-forwarded-for', '0.0.0.0')
                       if isinstance(event.get('headers'), dict) else '0.0.0.0', 0),
            'headers': _headers_to_pairs(event.get('headers')),
        }
        response = asyncio.run(_run_asgi(scope, body_bytes))
        body_out = bytes(response['body'])
        headers = {}
        for name, value in response['headers']:
            name = name.decode('latin-1') if isinstance(name, bytes) else str(name)
            value = value.decode('latin-1') if isinstance(value, bytes) else str(value)
            if name.lower() in ('content-length', 'transfer-encoding'):
                continue
            headers[name] = value
        return {
            'statusCode': response['status'],
            'headers': headers,
            'body': base64.b64encode(body_out).decode('ascii'),
            'isBase64Encoded': True,
        }
    except Exception as e:
        import traceback
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'status': 'error',
                                'error': 'handler: %s' % traceback.format_exc()[-400:]}),
            'isBase64Encoded': False,
        }
