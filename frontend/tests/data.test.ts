import assert from 'node:assert/strict'
import test from 'node:test'
import { products, orders, delta, rangeOrders, summarize, salesSeries, orderTotal } from '../src/data.ts'
import type { Order } from '../src/data.ts'
const o:Order={id:'test',day:0,customer:'Demo',productId:'P01',quantity:2,unitPrice:5000,unitCost:2000,discount:1000,status:'Completed'}
test('net sales and gross profit use historical item cost and discount',()=>{assert.equal(orderTotal(o),9000);assert.deepEqual(summarize([o]),{netSales:9000,grossProfit:5000,completed:1,returned:0})})
test('returned, processing and cancelled orders excluded from revenue',()=>{assert.deepEqual(summarize([{...o,status:'Returned'},{...o,status:'Processing'},{...o,status:'Cancelled'}]),{netSales:0,grossProfit:0,completed:0,returned:1})})
test('equal-length ranges do not overlap',()=>{const current=rangeOrders(orders,30);const previous=rangeOrders(orders,30,30);assert.ok(current.length>0&&previous.length>0);assert.ok(current.every(a=>a.day<30));assert.ok(previous.every(a=>a.day>=30&&a.day<60))})
test('chart totals equal the summary for each period',()=>{for(const days of [7,30,90]){const s=salesSeries(orders,days);assert.equal(s.reduce((a,b)=>a+b.current,0),summarize(rangeOrders(orders,days)).netSales);assert.equal(s.reduce((a,b)=>a+b.previous,0),summarize(rangeOrders(orders,days,days)).netSales)}})
test('zero prior sales does not cause division by zero',()=>{assert.equal(delta(100,0),null);assert.equal(delta(120,100),20)})
test('demo inventory counts are nonnegative',()=>{assert.ok(products.every(p=>p.available>=0));assert.ok(products.some(p=>p.available===0))})
