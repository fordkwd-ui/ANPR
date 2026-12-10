import React from 'react';

export function HsrpPlate({ plate, rawPlate, isValid = true }) {
  const displayPlate = (plate || rawPlate || 'UNKNOWN').toUpperCase();

  return (
    <div
      className={`hsrp-plate ${isValid ? '' : 'invalid'}`}
      title={isValid ? 'Official HSRP Plate (Valid format)' : 'Unrecognized plate format — Manual check required'}
    >
      <div className="hsrp-plate-blue-strip">
        <div className="hsrp-chakra-symbol" />
        <span className="hsrp-ind-text">IND</span>
      </div>
      <div className="hsrp-number">
        {displayPlate}
      </div>
    </div>
  );
}
