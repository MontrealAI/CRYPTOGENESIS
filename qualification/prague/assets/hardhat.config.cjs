const url = process.env.SOV_TEST_RPC;
if (!/^http:\/\/127\.0\.0\.1:\d+\/$/.test(url)) throw Error('Expected a loopback checkpoint');
module.exports = {defaultNetwork:'checkpoint', networks:{checkpoint:{url, accounts:[]}}};
