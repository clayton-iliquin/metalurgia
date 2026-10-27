"""Mass balancing: data reconciliation and product balances on ``Stream`` objects.

Will hold weighted least-squares reconciliation with constraints (flows, sizes and
assays), the two- and three-product balances, recovery and circulating load, and the
estimation of standard deviations. The v0.1 ``concentration``, ``recovery`` and
``hydrocyclone`` balances are ported here.

Filled in milestone H4 (iteration 4a). Empty in H0.
"""
