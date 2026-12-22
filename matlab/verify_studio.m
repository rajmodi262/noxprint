function report = verify_studio(draw)
%VERIFY_STUDIO Verify a complete Studio export bundle with base MATLAB.
% From the extracted folder run: report = verify_studio
% Run verify_studio(false) for a headless check in MATLAB or Octave.
if nargin < 1, draw = true; end
here = fileparts(mfilename('fullpath'));
addpath(here);
run_score_tests();
run_forecast_tests();
test_nox_diagnose();
report = struct('runtime',version,'scenarios',4,'fixture_checks',228, ...
    'sample_trips',0,'sample_checks',0,'largest_score_error',0,'alerts',0);
for k = 1:6
    trip = fullfile(here,sprintf('trip_%d.csv',k));
    reference = fullfile(here,sprintf('reference_%d.csv',k));
    assert(exist(trip,'file')==2 && exist(reference,'file')==2, ...
        'Use the extracted verification bundle built by tools/matlab_pack.py.');
    r = nox_diagnose(trip);
    ref = dlmread(reference,',',1,0);
    assert(isequal(size(ref),[numel(r.score),3]),'Wrong number of reference rows.');
    assert(all(abs(r.end_h-ref(:,1)) < 1e-10),'Elapsed times differ.');
    err = max(abs(r.score-ref(:,2)));
    assert(err < 1e-10 && isequal(double(r.flagged),ref(:,3)),'Decision or score mismatch.');
    report.sample_trips = k;
    report.sample_checks = report.sample_checks + numel(r.score);
    report.alerts = report.alerts + sum(r.flagged);
    report.largest_score_error = max(report.largest_score_error,err);
    fprintf('Trip %d    %3d checks    %3d alerts    %s\n',k,numel(r.score),sum(r.flagged),r.pattern);
end
assert(report.sample_checks==500,'Unexpected sample set.');
fprintf('PASS    %s    228 scenario checks + 500 sample checks    max sample error %.3g\n', ...
    report.runtime,report.largest_score_error);
fprintf('Implementation agreement only. Field accuracy requires independent outcomes.\n');
if draw
    x = dlmread(fullfile(here,'test_inputs.csv'),',',1,0);
    y = dlmread(fullfile(here,'test_expected.csv'),',',1,0);
    names = {'Unchanged recording','Simulated catalyst loss','Simulated sensor drift','Simulated stuck sensor'};
    figure('Name','NOxPrint | Engine C | Python and MATLAB comparison','Color','w','Position',[60 60 1080 650]);
    for j = 1:4
        sel = y(:,1)==j-1;
        h = x(sel,1);
        r = nox_diagnose(x(sel,2:end));
        subplot(2,2,j);
        plot(h,r.score,'o','MarkerSize',4,'Color',[0.01 0.42 0.45]);
        hold on
        plot([min(h) max(h)],[r.limit r.limit],'--','Color',[0.50 0.40 0.25]);
        plot(h(r.flagged),r.score(r.flagged),'o','Color',[0.84 0.25 0.10],'MarkerFaceColor',[0.84 0.25 0.10]);
        title(sprintf('%s  |  %d / %d alerts',names{j},sum(r.flagged),numel(h)));
        xlabel('Elapsed hours'); ylabel('Model score'); ylim([0 1.05]); grid on
    end
end
end
function run_score_tests()
test_nox_score;
end
function run_forecast_tests()
test_nox_outlook;
end
