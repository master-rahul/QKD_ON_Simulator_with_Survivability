clc;
clear;
close all;

figure('Units','inches','Position',[1 1 6 4]);
hold on;
grid on;
box on;

file_list = ["NP_LAR_FF", "NP_RFR_FF", "DPP_LAR_FF", ...
             "DPP_RFR_FF","SPP_RFR_FF", "TSKRA_SPP_RFR_FF"];

poly_order = 2;
frame_len  = 7;

markers     = {'o','s','^','d','v','o'};
line_styles = {'-','--',':','-.','--',':'};

for i = 1:length(file_list)

    item = file_list(i);
    file_path = sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', item);
    data = readtable(file_path);

    allocated     = data.allocated;
    traffic_load  = data.traffic_load;

    success_allocated = sgolayfilt(allocated, poly_order, frame_len);

    %% -------- AVERAGES --------

    % ---- All Traffic ----
    avg_all = mean(allocated);

    % ---- After 40 ----
    idx40 = traffic_load > 40;
    avg_after40 = mean(allocated(idx40));

    % ---- After 60 ----
    idx60 = traffic_load > 60;
    avg_after60 = mean(allocated(idx60));

    % ---- After 80 ----
    idx80 = traffic_load > 80;
    avg_after80 = mean(allocated(idx80));

    fprintf('%s -> Avg Alloc (All): %.2f | 40: %.2f | 60: %.2f | 80: %.2f\n', ...
        item, avg_all, avg_after40, avg_after60, avg_after80);

    %% -------- Plot --------
    plot(traffic_load, success_allocated, ...
        'LineWidth', 2, ...
        'DisplayName', item, ...
        'Marker', markers{i}, ...
        'LineStyle', line_styles{i}, ...
        'MarkerSize', 5);
end

xlabel('Traffic Load');
ylabel('Number of Requests Allocated');
title('Traffic Load vs Allocated Requests');
ylim([15 70])

legend('Location','northwest','Interpreter','none','FontSize',12);
set(gca,'FontSize',16);

hold off;

set(gcf,'PaperUnits','inches');
set(gcf,'PaperPosition',[0 0 6 4]);
set(gcf,'PaperSize',[6 4]);

print(gcf,'allocation_rfr.pdf','-dpdf','-r300');