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
	puts("LHDC4Linux ABR state-machine tests passed");
	return 0;
}
