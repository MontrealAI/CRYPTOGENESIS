"""Compact routing hint for a linked TEST history. This never establishes finality."""
import json
import re

META = ('closed', 'online', 'beat', 'until', 'pending', 'renewal')
MAX_FEED = 16384


def envelope(feed):
    """Take metadata and a single enriched terminal row, excluding the v1 prefix."""
    end = feed['entries'][-1]
    height = end['height']
    if (type(height) is not int or not 0 < height <= 2**53-1 or
            not re.fullmatch('bafkrei[a-z2-7]{52}', end['chunk'])):
        raise ValueError('Invalid linked head')
    for name in ('ids', 'requests'):
        values = end[name]
        if (not isinstance(values, list) or len(values) > 64 or
                not all(re.fullmatch('[0-9a-f]{64}', item) for item in values)):
            raise ValueError('Invalid transaction references')
    entry = {name: end[name] for name in ('height', 'chain', 'ids', 'requests', 'tip')}
    entry['cid'] = end['chunk']
    result = {name: feed[name] for name in META}
    result.update(schema='node-native-feed-2', entries=[entry])
    if len(json.dumps(result, allow_nan=False).encode()) > MAX_FEED:
        raise ValueError('Oversized compact feed')
    return result
