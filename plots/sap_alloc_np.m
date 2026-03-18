clc;
clear;
close all;

figure('Units','inches','Position',[1 1 6 4]);
hold on;
grid on;
box on;

file_list = ["NP_RFR_FF", "NP_MDR_FF", "NP_MHR_FF", "NP_LAR_FF", "NP_MIX_FF"];

poly_order = 2;
frame_len = 7;

markers     = {'o','s','p','^','d'};   % diamond added
line_styles = {'-','--',':','-.','-'}; % reuse solid, but now intentional

for i = 1:length(file_list)
    item = file_list(i);
    file_path = sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', item);
    data = readtable(file_path);

    allocated = data.allocated;
    traffic_load = data.traffic_load;

    success_allocated = sgolayfilt(allocated, poly_order, frame_len);

    plot(traffic_load, success_allocated, ...
        'LineWidth', 1.5, ...
        'DisplayName', item, ...
        'Marker', markers{i}, ...
        'LineStyle', line_styles{i}, ...
        'MarkerSize', 5);
end

xlabel('Traffic Load');
ylabel('Number of Requests Allocated');
ylim([25 65]);
yticks(20:10:70);
title('Traffic Load vs Allocated Requests');

legend('Location','northwest','Interpreter','none','FontSize',12);
set(gca,'FontSize',16);

hold off;

set(gcf,'PaperUnits','inches');
set(gcf,'PaperPosition',[0 0 6 4]);
set(gcf,'PaperSize',[6 4]);

print(gcf,'allocation_rfr.pdf','-dpdf','-r300');