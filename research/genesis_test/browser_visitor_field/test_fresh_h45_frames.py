from unittest import TestCase
from fresh_h45_frames import send,read,MAX,encode
from collections import deque


class Frames(TestCase):
    def write(self,b):
        self.assertLessEqual(len(b),MAX)
        self.frames.append(b)

    def read(self,n=MAX):
        b=self.frames.popleft()
        self.assertLessEqual(len(b),n)
        return b

    def test_archived_size(self):
        self.frames=deque()
        raw=encode(dict(packet="a"*25824378))
        send(self,raw)
        self.assertEqual(read(self),raw)
        self.assertFalse(self.frames)

    def test_drift(self):
        self.frames=deque()
        send(self,b'x'*(MAX+1))
        self.frames[-1]=b'z'
        self.assertRaises(ValueError,read,self)

    def test_length(self):
        self.frames=deque([encode(dict(kind='locked-assets/1',size=2**31,sha256='0'*64))])
        self.assertRaises(ValueError,read,self)
