import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createLocalDelivery, LOCAL_ROUTES, LOCAL_SAVE_KEY } from '../src/simulation/local-delivery.ts';
import { createPlayerState } from '../src/simulation/player.ts';
import { deliveryTarget } from '../src/ui/delivery-navigation.ts';

function makeStorage() {
  const data = new Map();
  return {
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => data.set(key, value),
  };
}

test('resumes a local delivery, settles once after reload and persists the scooter upgrade', () => {
  const storage = makeStorage();
  let player = createPlayerState();
  let jobs = createLocalDelivery(player, storage, () => 0);
  const first = jobs.dispatch({ action: 'accept' }, true).profile.order;
  assert.equal(jobs.dispatch({ action: 'accept' }, true).profile.order.id, first.id);
  assert.equal(jobs.dispatch({ action: 'pickup', orderId: first.id }, false).error, 'too_far_from_pickup');
  player.position = { ...first.pickup };
  player.mounted = true;
  assert.equal(jobs.dispatch({ action: 'pickup', orderId: first.id }, false).profile.order.status, 'heading_to_delivery');

  player = createPlayerState();
  jobs = createLocalDelivery(player, storage, () => 1000);
  assert.equal(player.mounted, true);
  assert.deepEqual(player.position, first.pickup);
  assert.equal(jobs.dispatch({ action: 'sync' }, false).profile.order.status, 'heading_to_delivery');
  assert.equal(jobs.dispatch({ action: 'deliver', orderId: first.id }, false).error, 'too_far_from_delivery');
  player.position = { ...first.delivery };
  const settlement = jobs.dispatch({ action: 'deliver', orderId: first.id }, false).profile;
  assert.equal(settlement.balance, '96');
  assert.equal(settlement.messages.length, 1);

  player = createPlayerState();
  jobs = createLocalDelivery(player, storage, () => 2000);
  assert.deepEqual(jobs.dispatch({ action: 'deliver', orderId: first.id }, false).profile.messages, settlement.messages);
  assert.equal(jobs.dispatch({ action: 'upgrade_vehicle' }, true).error, 'insufficient_funds');
  assert.equal(jobs.nextRoute(), LOCAL_ROUTES[1]);
  const second = jobs.dispatch({ action: 'accept' }, true).profile.order;
  assert.equal(jobs.dispatch({ action: 'deliver', orderId: first.id }, false).error, 'order_not_found');
  player.position = { ...second.pickup };
  const pickup = jobs.dispatch({ action: 'pickup', orderId: second.id }, false).profile.order;
  assert.equal(deliveryTarget(pickup).name, '春熙路站外广场');
  player.position = { ...second.delivery };
  assert.equal(jobs.dispatch({ action: 'deliver', orderId: second.id }, false).profile.balance, '128');
  assert.equal(jobs.dispatch({ action: 'upgrade_vehicle' }, false).error, 'phone_closed');
  assert.equal(jobs.dispatch({ action: 'upgrade_vehicle' }, true).profile.balance, '8');
  assert.equal(jobs.dispatch({ action: 'upgrade_vehicle' }, true).profile.balance, '8');
  assert.equal(jobs.dispatch({ action: 'read', orderId: first.id }, true).profile.messages[1].unread, false);
  player = createPlayerState();
  jobs = createLocalDelivery(player, storage, () => 3000);
  assert.equal(player.vehicleUpgraded, true);
  assert.equal(jobs.nextRoute(), LOCAL_ROUTES[2]);
});

test('charges an expired local order once and keeps playing when storage is unavailable', () => {
  const storage = makeStorage();
  storage.setItem(LOCAL_SAVE_KEY, '{broken');
  let now = 0;
  let jobs = createLocalDelivery(createPlayerState(), storage, () => now);
  const order = jobs.dispatch({ action: 'accept' }, true).profile.order;
  now = order.expiresAt;
  jobs = createLocalDelivery(createPlayerState(), storage, () => now);
  assert.equal(jobs.updateDeadline(), true);
  assert.equal(jobs.updateDeadline(), false);
  assert.equal(jobs.dispatch({ action: 'sync' }, false).profile.balance, '58');
  assert.equal(jobs.dispatch({ action: 'sync' }, false).profile.messages.length, 1);

  jobs = createLocalDelivery(createPlayerState(), {
    getItem() { throw new Error('blocked'); },
    setItem() { throw new Error('blocked'); },
  });
  assert.equal(jobs.dispatch({ action: 'accept' }, true).profile.order.status, 'heading_to_pickup');
  assert.equal(jobs.canSave, false);
});
