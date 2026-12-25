SciTeX EDA
===========

Write down what a small circuit on a chip has to do. ``scitex-eda`` draws the
circuit and tests the drawing. If the circuit misses the goal, it changes the sizes
and tries again, and if no try works, it says so.

EDA is short for *electronic design automation*: software for designing chips.

For circuit designers: it takes a written requirement for an analog circuit and
returns a checked layout, with open-source EDA programs on the SKY130 process: sizing,
layout, DRC, LVS, extraction and a test bench that imports no design code.

.. code-block:: bash

   pip install scitex-eda

.. toctree::
   :maxdepth: 2

   installation
   quickstart
   procedure
   limitations
   api/scitex_eda

* :ref:`genindex`
