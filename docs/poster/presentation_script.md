# KidTrip Seattle: 3-minute poster script (Team 162)

About 400 spoken words, medium speed (130 to 140 words per minute), simple words. Point to the poster block named in brackets while you speak. Practise with a timer; if you are over 3:00, drop "The reviews..."-type details first and keep the ML and results parts.

---

**[Header] 0:00 – 0:15**

Hello, we are Team 162. Our project is called KidTrip Seattle. Imagine you are a parent planning a day out. Which places are good for kids? And is the weather safe for them?

**[Introduction] 0:15 – 0:30**

Map apps do not tell us if a place is good for children, and they do not warn us about bad weather. Our goal is simple: find the family-friendly places, and show them in a tool that changes with the weather.

**[Data and EDA] 0:30 – 0:55**

We used Google Local data for Washington State: 121 thousand places and 16 million reviews. Most places are not for leisure, for example offices and shops. We kept about 32 thousand places and removed places only for adults, like bars.

**[ML task, methods] 0:55 – 1:40** (this is the main part)

The main question is: how do we decide if a place is family-friendly? First, we made training examples. About five thousand places are positive, for example parks, museums and pools, and also 60 restaurants that we checked by hand. About two and a half thousand places are negative, like bars and night clubs. For every place, we used the words from the reviews. Then we compared seven models. Five learn without examples, for example clustering. Two learn from our examples: logistic regression and a linear SVM. We tested them in two ways. The easy test: do they agree with our examples? The hard test: we hide the 60 restaurants and count how many each model finds.

**[Results] 1:40 – 2:25**

On the easy test, the two learning models win, with an F1 score of 0.99. But the hard test is more honest, because our examples come from categories. Here, the best model finds only 45 percent of the hidden restaurants, and logistic regression finds 40 percent. So the score helps, but it is not perfect. We chose logistic regression, because it is almost as accurate as the SVM, and it gives us a probability.

**[Explorer] 2:25 – 2:50**

The result goes into our explorer. Parents can filter by age, indoor or outdoor, and season. The tool reads the live weather. If the chance of rain, snow or storm is 50 percent or more, or if it is too hot or too cold for children, indoor places go to the top. This picture uses a simulated rainy forecast. Parents can also get a route.

**[Conclusions] 2:50 – 3:00**

To finish: we compared seven models, chose one, and connected it to a weather-aware tool. Our limits are the small hard test, weak age labels, and no user study yet. Thank you! We are happy to answer questions.

---

## Simple words to say (instead of jargon)

| On the poster | Say |
|---|---|
| positives / negatives | good examples / bad examples |
| TF-IDF features | counts of important words |
| unsupervised | learn without examples |
| supervised | learn from our examples |
| F1 score, AUC | accuracy score (1 is perfect) |
| recall (hard test) | how many of the 60 restaurants it finds |
| heat index, wind chill | how hot / cold it feels |

## Easy answers for questions

- **Why is the hard test only 60 places?** Parents' lists are small. We checked these restaurants by hand, and this is the only list that is not based on categories.
- **Why logistic regression, not the SVM?** The SVM is a little better on the hard test (45% vs 40%). Logistic regression is almost the same on the easy test and gives a probability that we can use to rank places.
- **Why 50 percent rain chance?** Below 50 percent, rain is less likely than not, so we do not change the list. Heat index 90 °F or more and wind chill 20 °F or less are the limits that pediatricians give for children.
- **Is Figure 8 real?** The screenshot uses a simulated rainy forecast so that the rule is visible. The real forecast, the rules and the places are the same as in the live tool.
- **What is next?** More hand-checked examples, better age labels, and a user study with parents.

## Time check

| Part | Seconds |
|---|---:|
| Problem and goal | 30 |
| Data | 25 |
| ML methods | 45 |
| Results | 45 |
| Explorer | 25 |
| Conclusion | 10 |
| **Total** | **180** |
