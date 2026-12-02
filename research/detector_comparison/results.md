
### Fast-DetectGPT (current)
| threshold | FPR pubmed | FPR mage_sci | FPR mage_other | FPR mage_ood_gpt4 | TPR claude_medical | TPR mage_sci | TPR mage_ood_gpt4 | TPR mage_ood_gpt4_para | asthma paper share | polished TPR | pair-human FPR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 (default) = 0.5000 | 12% (6%–21%) | 4% (1%–11%) | 7% (3%–15%) | 15% (8%–24%) | 0% (0%–19%) | 37% (27%–49%) | 81% (71%–89%) | 16% (9%–26%) | 0% | 0/10 | 0/10 |
| 5% FPR, all human = 0.6615 | 8% (4%–16%) | 3% (1%–9%) | 4% (1%–11%) | 9% (5%–18%) | 0% (0%–19%) | 35% (25%–46%) | 72% (61%–81%) | 11% (6%–20%) | 0% | 0/10 | 0/10 |
| 5% FPR, medical human = 0.7649 | 7% (3%–15%) | 1% (0%–7%) | 0% (0%–5%) | 8% (4%–16%) | 0% (0%–19%) | 35% (25%–46%) | 71% (60%–80%) | 8% (4%–16%) | 0% | 0/10 | 0/10 |
asthma paper word-weighted mean P = 0.01

### Fakespot RoBERTa
| threshold | FPR pubmed | FPR mage_sci | FPR mage_other | FPR mage_ood_gpt4 | TPR claude_medical | TPR mage_sci | TPR mage_ood_gpt4 | TPR mage_ood_gpt4_para | asthma paper share | polished TPR | pair-human FPR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 (default) = 0.5000 | 33% (24%–45%) | 11% (6%–20%) | 67% (55%–76%) | 67% (55%–76%) | 88% (64%–97%) | 93% (85%–97%) | 100% (95%–100%) | 100% (95%–100%) | 14% | 8/10 | 1/10 |
| 5% FPR, all human = 0.9987 | 0% (0%–5%) | 0% (0%–5%) | 17% (10%–27%) | 17% (10%–27%) | 0% (0%–19%) | 72% (61%–81%) | 95% (87%–98%) | 72% (61%–81%) | 0% | 0/10 | 0/10 |
| 5% FPR, medical human = 0.9562 | 7% (3%–15%) | 0% (0%–5%) | 48% (37%–59%) | 48% (37%–59%) | 56% (33%–77%) | 85% (76%–92%) | 96% (89%–99%) | 91% (82%–95%) | 7% | 4/10 | 0/10 |
asthma paper word-weighted mean P = 0.21

### Desklib general
| threshold | FPR pubmed | FPR mage_sci | FPR mage_other | FPR mage_ood_gpt4 | TPR claude_medical | TPR mage_sci | TPR mage_ood_gpt4 | TPR mage_ood_gpt4_para | asthma paper share | polished TPR | pair-human FPR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 (default) = 0.5000 | 45% (35%–57%) | 12% (6%–21%) | 12% (6%–21%) | 19% (11%–29%) | 100% (81%–100%) | 96% (89%–99%) | 99% (93%–100%) | 84% (74%–91%) | 42% | 8/10 | 4/10 |
| 5% FPR, all human = 0.8977 | 21% (14%–32%) | 3% (1%–9%) | 3% (1%–9%) | 8% (4%–16%) | 100% (81%–100%) | 88% (79%–94%) | 99% (93%–100%) | 65% (54%–75%) | 7% | 7/10 | 1/10 |
| 5% FPR, medical human = 0.9760 | 8% (4%–16%) | 0% (0%–5%) | 1% (0%–7%) | 5% (2%–13%) | 94% (72%–99%) | 80% (70%–87%) | 96% (89%–99%) | 51% (40%–62%) | 0% | 4/10 | 0/10 |
asthma paper word-weighted mean P = 0.42

### Desklib academic
| threshold | FPR pubmed | FPR mage_sci | FPR mage_other | FPR mage_ood_gpt4 | TPR claude_medical | TPR mage_sci | TPR mage_ood_gpt4 | TPR mage_ood_gpt4_para | asthma paper share | polished TPR | pair-human FPR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 (default) = 0.5000 | 61% (50%–72%) | 83% (73%–90%) | 41% (31%–53%) | 47% (36%–58%) | 100% (81%–100%) | 100% (95%–100%) | 100% (95%–100%) | 95% (87%–98%) | 60% | 9/10 | 6/10 |
| 5% FPR, all human = 0.9991 | 5% (2%–13%) | 19% (11%–29%) | 4% (1%–11%) | 1% (0%–7%) | 100% (81%–100%) | 88% (79%–94%) | 91% (82%–95%) | 35% (25%–46%) | 0% | 1/10 | 0/10 |
| 5% FPR, medical human = 0.9963 | 9% (5%–18%) | 39% (28%–50%) | 4% (1%–11%) | 11% (6%–20%) | 100% (81%–100%) | 92% (84%–96%) | 97% (91%–99%) | 61% (50%–72%) | 0% | 3/10 | 2/10 |
asthma paper word-weighted mean P = 0.57

### Mixed documents (300 simulated, 6 windows each): mean absolute error of the AI share
| detector | share @0.5 | share @5% FPR all-human | share @5% FPR medical | mean probability |
|---|---|---|---|---|
| Fast-DetectGPT (current) | 0.21 | 0.22 | 0.22 | 0.20 |
| Fakespot RoBERTa | 0.12 | 0.09 | 0.06 | 0.13 |
| Desklib general | 0.15 | 0.08 | 0.06 | 0.16 |
| Desklib academic | 0.36 | 0.08 | 0.12 | 0.36 |
