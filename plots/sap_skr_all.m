clc;
clear;
close all;

figure('Units','inches','Position',[1 1 6 4]);
hold on;
grid on;
box on;

list_file = ["NP_RFR_FF","NP_LAR_FF", "DPP_RFR_FF", "DPP_LAR_FF","SPP_RFR_FF", "TSKRA_SPP_RFR_FF"];
num_algo = length(list_file);

colors = [
    0.0000 0.4470 0.7410;
    0.8500 0.3250 0.0980;
    0.9290 0.6940 0.1250;
    0.4940 0.1840 0.5560;
    0.4660 0.6740 0.1880;
];

data0 = readtable(sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', list_file(1)));
traffic_load = data0.traffic_load;
num_loads = length(traffic_load);

success_mat = zeros(num_loads, num_algo);

for i = 1:num_algo

    file_path = sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', list_file(i));
    data = readtable(file_path);

    allocated = data.allocated;
    blocked   = data.blocked;
    total_req = allocated + blocked;

    success_ratio = allocated ./ total_req;
    success_mat(:,i) = success_ratio;

    success_percent = success_ratio * 100;

    % ---- Averages ----
    avg_all  = mean(success_percent);

    idx40 = traffic_load > 40;
    avg_40 = mean(success_percent(idx40));

    idx60 = traffic_load > 60;
    avg_60 = mean(success_percent(idx60));

    idx80 = traffic_load > 80;
    avg_80 = mean(success_percent(idx80));

    fprintf('%s: %.2f%% | 40: %.2f%% | 60: %.2f%% | 80: %.2f%%\n', ...
        list_file(i), avg_all, avg_40, avg_60, avg_80);

end

b = bar(traffic_load, success_mat, 'grouped');

for i = 1:num_algo
    b(i).FaceColor = colors(i,:);
end

xlabel('Traffic Load');
ylabel('Success Rate');
title('Traffic Load vs Success Rate');
ylim([0 1.05]);

legend(list_file, 'Location','southwest','Interpreter','none','FontSize',12);
set(gca,'FontSize',16);

hold off;

set(gcf,'PaperUnits','inches');
set(gcf,'PaperPosition',[0 0 6 4]);
set(gcf,'PaperSize',[6 4]);

print(gcf,'success_rate.pdf','-dpdf','-r300');