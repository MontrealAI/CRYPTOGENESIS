"""Connect the actual controller argv to the host broker without contacting AWS."""
from pathlib import Path
import tempfile
import unittest
import cloudshell_host_bridge as bridge
import pending_aws_eice as provider
import pending_eice_operator as operator
from test_cloudshell_host_bridge import cfg, authority, packet
from test_pending_aws_eice import setup, NOW, h


class HostContract(unittest.TestCase):
    def test_controller_through_preview_and_live_selectors(self):
        plan, config, fake, kw = setup()
        config["profile"] = None
        c = cfg()
        c.update(run=plan["run"], plan_sha=operator.digest(plan),
                 not_before=plan["not_before"], stop=plan["latest_stop"],
                 gateway=config["gateway"],
                 schedules=[dict(group=s["group"],name=s["name"])
                            for label in ("stop","cleanup") for s in config[label]])
        with tempfile.TemporaryDirectory() as d:
            hosts = Path(d)/"known_hosts"
            marker = Path(d)/"marker"
            hosts.write_text("".join(f"community-00001-{n} {v['host_key']}\n"
                                     for n,v in sorted(config["seats"].items())))
            hosts.chmod(0o600)
            marker.touch(mode=0o600)
            config.update(identity_file=str(marker), known_hosts=str(hosts))
            c.update(client_hosts=str(hosts), client_identity_marker=str(marker))
            preview = bridge.Scope(c, clock=lambda: NOW)
            live = bridge.Scope(c, authority(c), clock=lambda: NOW)
            phases=[]
            def cli(argv, timeout):
                request=packet(c,"aws",argv[1:])
                kind,host=live.select(request)
                if kind=="read":
                    self.assertEqual(preview.select(request), (kind,host))
                else:
                    with self.assertRaises(bridge.Hold):
                        preview.select(request)
                    phases.append(kind)
                return fake.aws(argv,timeout)
            kw.update(private_config_sha=operator.digest(config),argv_json=cli)
            aws=provider.AwsEice(plan,config,c["client_aws"],**kw)
            aws.read_only(plan,h(12))
            self.assertEqual(phases,[])
            aws.start_existing_exact(plan)
            try:
                for seat in operator.SEATS:
                    args=aws.ssh_argv(seat,provider.GUEST_ENTRY,c["stop"])[1:]
                    for command in (bridge.GUEST,bridge.STAGE):
                        request=packet(c,"ssh",args[:-1]+[command])
                        with self.assertRaises(bridge.Hold):
                            preview.select(request)
                        mode,host=live.select(request)
                        self.assertEqual(mode,"ssh")
                        self.assertIn(c["host_identity"],host)
                        self.assertEqual(host[-1],command)
            finally:
                aws.stop_existing_exact_and_cleanup(plan)
            self.assertEqual(phases,["start","cleanup","cleanup"])
            self.assertFalse(aws.read_only(plan,h(13))["temporary_rules_present"])
