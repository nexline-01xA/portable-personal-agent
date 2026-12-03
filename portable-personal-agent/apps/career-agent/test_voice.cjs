const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const context={setInterval(){},window:{addEventListener(){}},document:{addEventListener(){}},performance:{now:()=>0}};
vm.runInNewContext(fs.readFileSync('static/voice.js','utf8')+';globalThis.exported={VoiceActivity,voiceCommand};',context);
const {VoiceActivity,voiceCommand}=context.exported;
assert.equal(voiceCommand('Waypoint, open Chrome'),'open Chrome');
assert.equal(voiceCommand('hey way point call Test Mentor'),'call Test Mentor');
assert.equal(voiceCommand('call Test Mentor'),'');
assert.equal(voiceCommand('call Test Mentor',false),'call Test Mentor');
let vad=new VoiceActivity(0);assert.equal(vad.update(0,12001),'discard');
vad=new VoiceActivity(0);vad.update(.1,100);vad.update(.1,200);vad.update(.1,300);assert.equal(vad.update(0,1000),null);assert.equal(vad.update(0,2200),'transcribe');
vad=new VoiceActivity(0);vad.update(.1,100);vad.update(.1,200);vad.update(.1,300);assert.equal(vad.update(.1,28001),'transcribe');
console.log('Voice wake phrase, silence detection and duration limits passed');

assert.equal(voiceCommand("Waypoint. Open Chrome."),"Open Chrome");
let quiet=new VoiceActivity(0);quiet.update(.009,100);quiet.update(.009,200);quiet.update(.009,300);assert.equal(quiet.heard,true);
