%TEST_NOX_OUTLOOK  Checks with known answers. Press Run.
addpath(fileparts(mfilename('fullpath')));
[low, middle, high] = nox_outlook(2 * ones(80, 1), 2 * ones(80, 1));
assert(abs(middle - 1) < 1e-9 && low < 1 && high > 1);          % a steady engine is expected to stay at 1
[~, up] = nox_outlook(2 * ones(80, 1), linspace(2, 4, 80)');
assert(up > 1.5);                                               % a rising engine is not expected to fall back at once
assert(isnan(nox_outlook(ones(10, 1), ones(20, 1))));           % too short
assert(nox_outlook(zeros(80, 1), zeros(80, 1)) >= 0);           % never below zero
disp('All nox_outlook tests passed');
