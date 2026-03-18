clc;
clear;
close all;

% ---- Algorithms ----
list_file = ["NP_RFR_FF", "NP_LAR_FF", "DPP_RFR_FF", "DPP_LAR_FF","SPP_RFR_FF", "TSKRA_SPP_RFR_FF"];
markers     = {'o','s','^','d','v','o'};
line_styles = {'-','--',':','-.','--',':'};

colors = [
    0.0000 0.4470 0.7410;
    0.8500 0.3250 0.0980;
    0.9290 0.6940 0.1250;
    0.4940 0.1840 0.5560;
    0.4660 0.6740 0.1880;
    0.4660 0.6740 0.5880;
];

poly_order = 2;
frame_len  = 5;

figure('Units','inches','Position',[1 1 6 4]);
hold on;
grid on;
box on;

for i = 1:length(list_file)

    item = list_file(i);

    % ---- Read Slot Metrics ----
    file_slot = sprintf('../src/metrics_slot/slot_metrics_%s.csv', item);
    data_slot = readtable(file_slot);

    % ---- Read Allocator Metrics ----
    file_alloc = sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', item);
    data_alloc = readtable(file_alloc);

    traffic_load = data_slot.traffic_load(:);
    failed       = data_slot.failed_request(:);

    allocated = data_alloc.allocated(:);
    blocked   = data_alloc.blocked(:);
    total_req = allocated + blocked;

    % ---- Align lengths ----
    min_len = min([length(traffic_load), length(failed), length(total_req)]);
    traffic_load = traffic_load(1:min_len);
    failed       = failed(1:min_len);
    total_req    = total_req(1:min_len);

    % ---- Compute Failure Probability ----
    failure_prob = zeros(size(failed));
    valid_idx = total_req > 0;
    failure_prob(valid_idx) = failed(valid_idx) ./ total_req(valid_idx);

    % ---- Smoothing ----
    if length(failure_prob) >= frame_len
        failure_smooth = sgolayfilt(failure_prob, poly_order, frame_len);
    else
        failure_smooth = failure_prob;
    end

    failure_smooth = max(min(failure_smooth,1),0);

    % ---- Convert to percentage ----
    failure_percent = failure_prob * 100;

    % ---- Averages ----
    avg_all = mean(failure_percent);

    idx40 = traffic_load > 40;
    avg_40 = mean(failure_percent(idx40));

    idx60 = traffic_load > 60;
    avg_60 = mean(failure_percent(idx60));

    idx80 = traffic_load > 80;
    avg_80 = mean(failure_percent(idx80));

    fprintf('%s: %.2f%% | 40: %.2f%% | 60: %.2f%% | 80: %.2f%%\n', ...
        item, avg_all, avg_40, avg_60, avg_80);

    % ---- Plot ----
    plot(traffic_load, failure_smooth, ...
        'LineWidth', 2.0, ...
        'Marker', markers{i}, ...
        'LineStyle', line_styles{i}, ...
        'Color', colors(i,:), ...
        'MarkerFaceColor', colors(i,:), ...
        'MarkerSize', 6, ...
        'DisplayName', item);
end

xlabel('Traffic Load');
ylabel('Failure Probability');
title('Traffic Load vs Failure Probability');

xlim([40 max(traffic_load)]);
ylim([0.1 0.7]);

legend('Location','northwest','Interpreter','none','FontSize',12);
set(gca,'FontSize',16);

hold off;

set(gcf,'PaperUnits','inches');
set(gcf,'PaperPosition',[0 0 6 4]);
set(gcf,'PaperSize',[6 4]);

print(gcf,'failure_probability.pdf','-dpdf','-r300');