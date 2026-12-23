import unittest,json,time
from unittest.mock import patch
from fresh_h45_instance_connect import refresh,SEATS,digest

class Access(unittest.TestCase):
    def setUp(self):
        self.seat=next(iter(SEATS))
        i='i-'+'a'*17
        t=int(time.time())
        self.who=dict(Account='1'*12,Arn='test-only')
        self.plan=dict(approved_from=t-1,stop=dict(at=t+600),gateway=dict(host=digest(dict(host=i))),
          seats={self.seat:dict(host=digest(dict(host=i)),volume=digest(dict(volume='v')))})
        self.cfg=dict(instance=i,aws='/usr/local/bin/aws',account=self.who['Account'],
          operator=digest(dict(operator='test-only')),identity='ephemeral',
          seats={self.seat:dict(instance=i,volume='v',root_volume='r')})
        self.host=dict(InstanceId=i,State=dict(Name='running'),RootDeviceName='/dev/root',
          Placement=dict(AvailabilityZone='us-east-2a'),BlockDeviceMappings=[
          dict(DeviceName='/dev/'+n,Ebs=dict(Status='attached',VolumeId=v))
          for n,v in [('root','r'),('sdf','v')]])
        self.calls=[]
    def invoke(self,seat,success=True):
        response=dict(Reservations=[dict(OwnerId='1'*12,Instances=[self.host])])
        def aws(cmd,**kw):
            self.calls.append(cmd)
            return json.dumps([self.who,response,dict(Success=success)][len(self.calls)-1])
        with patch('fresh_h45_instance_connect.public',return_value='public-only'),patch(
                'subprocess.check_output',side_effect=aws):
            refresh(self.cfg,self.plan,seat)
    def test_correct_seat(self):
        self.invoke(self.seat)
        self.assertEqual(self.calls[-1][-4:],['--instance-os-user','ubuntu','--ssh-public-key','public-only'])
    def test_wrong_device(self):
        self.host['BlockDeviceMappings'].pop()
        self.assertRaises(ValueError,self.invoke,self.seat)
        self.assertEqual(len(self.calls),2)
    def test_rejected_gateway(self):
        self.assertRaises(ValueError,self.invoke,None,False)
    def test_wrong_authority(self):
        self.who['Arn']='changed'
        self.assertRaises(ValueError,self.invoke,self.seat)
        self.assertEqual(len(self.calls),1)
