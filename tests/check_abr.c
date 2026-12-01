/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <assert.h>
#include <stdio.h>
#include "lhdc4linux-abr.h"
int main(void)
{
	struct lhdc_abr_state s = {0};
	unsigned int q = 3, retry, i, k;
	for (k = 3; k < 8; k++) {
		for (i = 0; i < 49; i++)
			assert(lhdc_abr_step(&s, q, 8, 0, &retry) == q);
		q = lhdc_abr_step(&s, q, 8, 0, &retry);
		assert(q == k + 1);
	}
	assert(lhdc_abr_step(&s, q, 8, 0, &retry) == 8);
	assert(lhdc_abr_step(&s, q, 8, 16, &retry) == 8);
	q = lhdc_abr_step(&s, q, 8, 16, &retry);
	assert(q == 7 && retry == 600 && s.retry[8] == 600);
	q = lhdc_abr_step(&s, q, 8, 26, &retry);
	assert(q == 6 && retry == 0 && s.retry[7] == 0 && s.grace == 5);
	for (i = 0; i < 5; i++)
		assert(lhdc_abr_step(&s, q, 8, 0, &retry) == 6);
	for (i = 0; i < 49; i++)
		assert(lhdc_abr_step(&s, q, 8, 0, &retry) == 6);
	q = lhdc_abr_step(&s, q, 8, 0, &retry);
	assert(q == 7);
	while (s.retry[8] > 1)
		assert(lhdc_abr_step(&s, q, 8, 0, &retry) == 7);
	q = lhdc_abr_step(&s, q, 8, 0, &retry);
	assert(q == 8);
	q = lhdc_abr_step(&s, q, 8, 24, &retry);
	assert(q == 6 && retry == 1200 && s.retry[8] == 1200);
	for (i = 0; i < 5; i++)
		assert(lhdc_abr_step(&s, q, 8, 0, &retry) == 6);
	/* Explicit floor, independent tier escalation, 96 kHz ceiling. */
	s = (struct lhdc_abr_state){0};
	assert(lhdc_abr_step(&s, 3, 9, 26, &retry) == 3);
	s.tier[9] = 2;
	assert(lhdc_abr_step(&s, 9, 9, 24, &retry) == 7 && retry == 3000);
	s = (struct lhdc_abr_state){0};
	for (i = 0; i < 49; i++)
		assert(lhdc_abr_step(&s, 8, 9, 0, &retry) == 8);
	assert(lhdc_abr_step(&s, 8, 9, 0, &retry) == 9);
	assert(lhdc_abr_queue_band(2000, false) == 0);
	assert(lhdc_abr_queue_band(2001, false) == 5);
	assert(lhdc_abr_queue_band(5000, false) == 16);
	assert(lhdc_abr_queue_band(7500, false) == 20);
	assert(lhdc_abr_queue_band(10000, false) == 24);
	assert(lhdc_abr_queue_band(11500, false) == 26);
	assert(lhdc_abr_queue_band(0, true) == 26);
	/* Dec 1 13:19:25 trace: recovery is interrupted by a second
	 * congestion burst. No new penalty before the queue clears.
	 */
	s = (struct lhdc_abr_state){0};
	q = 7;
	assert(lhdc_abr_step(&s, q, 8, 16, &retry) == q);
	q = lhdc_abr_step(&s, q, 8, 16, &retry);
	assert(q == 6 && retry == 600);
	const unsigned int bands[] = {16, 16, 5, 5, 20};
	for (i = 0; i < sizeof(bands)/sizeof(bands[0]); i++) {
		assert(lhdc_abr_step(&s, q, 8, bands[i], &retry) == q);
		assert(retry == 0 && s.grace == 5);
	}
	q = lhdc_abr_step(&s, q, 8, 26, &retry);
	assert(q == 5 && retry == 0 && s.retry[6] == 0);
	for (i = 0; i < 4; i++)
		assert(lhdc_abr_step(&s, q, 8, 0, &retry) == q);
	assert(s.grace == 1);
	assert(lhdc_abr_step(&s, q, 8, 5, &retry) == q && s.grace == 5);
	for (i = 0; i < 5; i++)
		assert(lhdc_abr_step(&s, q, 8, 0, &retry) == q);
	assert(s.grace == 0);
	/* After full recovery, a new failure can be independently penalized. */
	q = lhdc_abr_step(&s, q, 8, 20, &retry);
	assert(q == 4 && retry == 600 && s.retry[5] == 600);
	/* Persistent non-emergency congestion must still trigger a reduction. */
	for (i = 0; i < 4; i++)
		assert(lhdc_abr_step(&s, q, 8, 16, &retry) == q);
	q = lhdc_abr_step(&s, q, 8, 16, &retry);
	assert(q == 3 && retry == 0 && s.retry[4] == 0);
	/* Both observed 900 kbps ramps from adaptive2. */
	assert(lhdc_abr_window_band(516, 1862, false, false) == 0);
	assert(lhdc_abr_window_band(3468, 4046, false, false) == 20);
	assert(lhdc_abr_window_band(1032, 1512, false, false) == 0);
	assert(lhdc_abr_window_band(2890, 4729, false, false) == 20);
	assert(lhdc_abr_window_band(2499, 4000, false, false) == 5);
	assert(lhdc_abr_window_band(2500, 3999, false, false) == 5);
	assert(lhdc_abr_window_band(2500, 4000, false, false) == 20);
	assert(lhdc_abr_window_band(2500, 4000, false, true) == 5);
	assert(lhdc_abr_window_band(3000, 10000, false, false) == 24);
	assert(lhdc_abr_window_band(0, 0, true, false) == 26);
	s = (struct lhdc_abr_state){0};
	q = lhdc_abr_step(&s, 8, 8,
			lhdc_abr_window_band(3468, 4046, false, false), &retry);
	assert(q == 7 && retry == 600 && s.grace == 5);
	puts("LHDC4Linux ABR state-machine tests passed");
	return 0;
}
