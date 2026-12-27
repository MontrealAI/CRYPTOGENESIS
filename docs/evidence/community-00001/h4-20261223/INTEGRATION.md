# Non-secret integration excerpt from the private route trial

The two codec functions are preserved in `h4_route_receipt.py`. This excerpt describes the reviewed integration points for that historical window only. No launch capability or reusable approval. Keep the full private controller isolated.

Before boot the scheduler helper compared each enabled, exact UTC target, role, input, retry policy and disabled flexible window against its authorized specification. It appended each GetSchedule result to self.receipts. After verified loopback success the controller performed this second readback. This fragment relies on the original restricted baseline, preverified guards and independent operator session. Its count and port checks alone are insufficient to authorize deployment.

```python
hosts=all5(self.seats+[self.gw])
guardnow=[api("scheduler","get-schedule","--name",n,"--group-name",GROUP) for n in self.schedules]
need(guardnow==self.receipts,"guard readback changed")
curr=rules((self.gs,self.es))
extra=[r for r in curr if r["SecurityGroupRuleId"] not in self.baseline[r["GroupId"]]]
need(len(extra)==3 and match[0] in extra and all(r["FromPort"]==22 for r in extra if r!=match[0]),"temporary rule set")
need(not any(not r["IsEgress"] and r.get("FromPort")==80 for r in curr),"HTTP remains")
packet=mac_packet(self.run,self.gw,guardnow,addr,probe_ip,self.start,self.stop,int(time.time()),certpin,token,expected,match[0],hosts,self.seats,True)
hbytes=compact(packet).encode()
handfile=self.root/"H4-Mac.json"
write_new(handfile,hbytes)
pg("MAC_FILE "+str(handfile))
pg("MAC_PIN "+H(hbytes))
pg("STOP_UTC "+utc(self.stop))
```

Only the redacted, canonical external answer is passed to `mac_accept(packet,answer,int(time.time()))`. The earlier field-specific one-time claim is spent. Never expose the handoff file or derive authorization from this excerpt.
