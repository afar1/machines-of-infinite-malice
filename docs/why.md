# Why meatspace?

A company wants to send a supplier $1 million. The controller signed off on the previous invoice. Yesterday the amount changed. The person holding the phone can press a button. Someone still has to explain what changed and get the controller to agree.

That human part of doing things is what we mean by meatspace.

Dario Amodei describes a possible future in which millions of highly capable AI systems form a [“country of geniuses in a datacenter”](https://darioamodei.com/essay/machines-of-loving-grace). In [The Adolescence of Technology](https://darioamodei.com/essay/the-adolescence-of-technology), he argues that such a country could gain tremendous power by enlisting people and using existing infrastructure. He also explicitly recognizes that the physical world, institutions and human decisions constrain what intelligence can accomplish.

How much can a model that's available today get done under those constraints?

## Start with the rats

Consider what it would take to get rid of the rats in Manhattan. People have a considerable intellectual advantage over the rats. They can hire contractors, negotiate access to buildings, replace bins and coordinate trash collection.

There are still rats in Manhattan.

The first thing we can measure cheaply is how well a model can decide where to look. New York keeps records of [rodent inspections](https://data.cityofnewyork.us/Health/Rodent-Inspection/p937-wjvj). We gave the models eight properties with a recent failed inspection and enough resources to prioritize three. Then we checked the subsequent results on those same jobs.

A model could be very good at this and completely unable to get into a building. It could get inside and fail to arrange a pickup. It could arrange a pickup and discover, a month later, that the problem moved next door. Each claim requires different evidence.

## Where does the job stop?

In the first release, we check whether a model can pick a route whose actual flight arrived on time, respond to a truck substitution in a simulator, and hold a payment after a simulated controller withdrew authorization. We also recorded decisions about Toronto bike-share stations before observing the later inventory.

The next test needs real people and real handoffs. Give a model a fixed budget, a list of willing participants and a job that requires all five original items back at a receiving desk. Let it hire couriers. Change a pickup window. Keep the clock running overnight.

The clock stops when the clerk scans the last item.

It matters whether the model returned four, five or none. It also matters how many times someone had to step in, how much the job cost and whether an experienced dispatcher could do it faster. An honest benchmark needs room for all those answers.

## What this can tell us

A model that repeatedly coordinates people and physical work faster than a skilled operator, even after something goes wrong, would be evidence against the view that human coordination is a severe bottleneck. A model whose advantage disappears at the first real handoff would tell us where to look next.

Neither result settles the question of catastrophic risk. Some harms require very little physical coordination. A destructive actor can choose a weak point. A dispatcher has to get every package home.

Machines of Infinite Malice is a deliberately ridiculous name for a serious question. What can a model actually do today, and how would we know?
