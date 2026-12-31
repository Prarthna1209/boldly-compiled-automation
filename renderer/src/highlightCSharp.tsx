import React from 'react';

const KEYWORDS = new Set([
  'abstract', 'as', 'async', 'await', 'base', 'bool', 'break', 'byte', 'case',
  'catch', 'char', 'class', 'const', 'continue', 'decimal', 'default', 'delegate',
  'do', 'double', 'else', 'enum', 'event', 'false', 'finally', 'float', 'for',
  'foreach', 'get', 'if', 'in', 'init', 'int', 'interface', 'internal', 'is',
  'lock', 'long', 'namespace', 'new', 'null', 'object', 'operator', 'out',
  'override', 'params', 'private', 'protected', 'public', 'readonly', 'record',
  'ref', 'required', 'return', 'sealed', 'set', 'short', 'static', 'string',
  'struct', 'switch', 'this', 'throw', 'true', 'try', 'typeof', 'using', 'var',
  'virtual', 'void', 'when', 'where', 'while', 'with', 'yield',
]);

const TYPES = new Set([
  'Console', 'Enumerable', 'Task', 'ValueTask', 'IEnumerable', 'IQueryable',
  'List', 'Dictionary', 'HashSet', 'Span', 'ReadOnlySpan', 'Memory', 'Channel',
  'CancellationToken', 'IServiceCollection', 'IServiceScopeFactory', 'WebApplication',
  'HttpContext', 'RequestDelegate', 'IOptions', 'IOptionsSnapshot', 'IOptionsMonitor',
  'BackgroundService', 'DbContext', 'StringBuilder', 'Stopwatch', 'Result', 'Order',
  'TimeSpan', 'DateTime', 'Guid', 'Exception', 'Action', 'Func',
]);

const TOKEN_REGEX =
  /(\/\/.*$|"(?:\\.|[^"\\])*"|\$"(?:\\.|[^"\\])*"|\b\d+(?:[._]\d+)*[mfdulMFDUL]?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)/g;

export function highlightCSharpLine(line: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  TOKEN_REGEX.lastIndex = 0;
  while ((match = TOKEN_REGEX.exec(line)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(
        <span key={key++} style={{ color: '#E2E8F0' }}>
          {line.slice(lastIndex, match.index)}
        </span>
      );
    }

    const token = match[0];
    let color = '#E2E8F0';

    if (token.startsWith('//')) {
      color = '#6A9955';
    } else if (token.startsWith('"') || token.startsWith('$"')) {
      color = '#CE9178';
    } else if (/^\d/.test(token)) {
      color = '#B5CEA8';
    } else if (KEYWORDS.has(token)) {
      color = '#C586C0';
    } else if (TYPES.has(token) || (/^[A-Z]/.test(token) && token.length > 1)) {
      color = '#4EC9B0';
    } else {
      const nextChar = line[match.index + token.length];
      if (nextChar === '(') {
        color = '#DCDCAA';
      } else {
        color = '#9CDCFE';
      }
    }

    nodes.push(
      <span key={key++} style={{ color }}>
        {token}
      </span>
    );
    lastIndex = match.index + token.length;
  }

  if (lastIndex < line.length) {
    nodes.push(
      <span key={key++} style={{ color: '#E2E8F0' }}>
        {line.slice(lastIndex)}
      </span>
    );
  }

  return nodes.length > 0 ? nodes : [<span key={0}>&nbsp;</span>];
}
