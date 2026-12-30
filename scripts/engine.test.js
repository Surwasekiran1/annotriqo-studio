"use strict";
const test=require("node:test"),assert=require("node:assert/strict"),e=require("../labels/static/labels/engine.js");
const a={type:"box",geometry:[.2,.2,.4,.3],label:"car"};
const close=(actual,expected)=>{assert.equal(actual.length,expected.length);actual.forEach((x,i)=>assert.ok(Math.abs(x-expected[i])<1e-8,JSON.stringify(actual)));};
test("native box hit and bounds",()=>{assert.equal(e.hit(a,[.4,.4],.01,.01),true);assert.equal(e.hit(a,[.9,.9],.01,.01),false);close(e.translate(a,1,-1).geometry,[.6,0,.4,.3]);close(a.geometry,[.2,.2,.4,.3]);});
test("resize maintains opposite corner, constrains crossing",()=>{assert.deepEqual(e.handle(a,[.2,.2],.01,.01),[0]);close(e.reshape(a,[0],[.1,.1]).geometry,[.1,.1,.5,.4]);const b=e.reshape(a,[0],[.9,.9]).geometry;assert.ok(b[2]>=.00099&&b[3]>=.00099);});
test("polygon vertex update and translation",()=>{const p={type:"polygon",geometry:[[[.1,.1],[.5,.1],[.5,.6]]],label:"road"};assert.equal(e.hit(p,[.4,.2],.01,.01),true);assert.deepEqual(e.handle(p,[.5,.1],.001,.001),[0,1]);assert.deepEqual(e.reshape(p,[0,1],[.7,.2]).geometry[0][1],[.7,.2]);close(e.translate(p,-1,1).geometry[0][0],[0,.5]);});
test("keypoint edit preserves visibility",()=>{const p={type:"keypoints",geometry:[[.1,.2,2],[0,0,0]],label:"person"};assert.deepEqual(e.handle(p,[.1,.2],.02,.02),[0]);assert.deepEqual(e.reshape(p,[0],[.4,.5]).geometry,[[.4,.5,2],[0,0,0]]);assert.equal(e.handle(p,[0,0],.01,.01),null);});
