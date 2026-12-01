// The deployment financial model, same math as deploy/model.py (tests/test_model.py checks they agree).
(function (root) {
  const MAX_UTILIZATION = 0.90, HOURS_PER_HAND_WEEK = 40.0;
  function run(tasks, a) {
    const paidH = a.shift_hours - a.paid_break_hours;
    const shiftsYear = a.shifts_per_day * a.days_per_year;
    const availS = paidH * 3600 * a.robot_uptime;
    const kits = tasks.reduce((s, t) => s + t.kits_per_shift, 0);
    const personS = tasks.reduce((s, t) => s + t.kits_per_shift * t.person_cycle_s, 0);
    const robotS = personS * a.speed_vs_person;
    const load = robotS / availS;
    const robots = Math.max(1, Math.ceil(load / MAX_UTILIZATION - 1e-9));
    const personHoursYear = personS / 3600 * shiftsYear;
    const laborValue = personHoursYear * a.loaded_labor_per_hour;
    const interventionH = kits * shiftsYear * a.interventions_per_100_kits / 100 * a.minutes_per_intervention / 60;
    const watchH = robots / a.robots_per_operator * a.operator_attention * paidH * shiftsYear;
    const operatorCost = (interventionH + watchH) * a.loaded_labor_per_hour;
    const robotWorkH = robotS / 3600 * shiftsYear;
    const handsYear = robotWorkH / (a.hand_life_weeks * HOURS_PER_HAND_WEEK) * 2;
    const handCost = handsYear * a.hand_cost;
    const robotCost = robots * a.robot_cost_per_year;
    const supportCost = robots * a.support_cost_per_year;
    const annualCost = robotCost + supportCost + operatorCost + handCost;
    const net = laborValue - annualCost;
    const room = laborValue - (robotCost + supportCost + operatorCost);
    return {
      robots, utilization: load / robots, labor_value: laborValue, operator_cost: operatorCost,
      operator_hours_year: interventionH + watchH, hands_per_year: handsYear, hand_cost: handCost,
      robot_cost: robotCost, support_cost: supportCost, annual_cost: annualCost, net_per_year: net,
      payback_months: net > 0 ? a.integration_one_time / net * 12 : null,
      breakeven_hand_weeks: room > 0 ? robotWorkH * 2 * a.hand_cost / room / HOURS_PER_HAND_WEEK : null,
    };
  }
  root.CellModel = { run };
  if (typeof module !== 'undefined') module.exports = { run };
})(typeof window !== 'undefined' ? window : globalThis);
